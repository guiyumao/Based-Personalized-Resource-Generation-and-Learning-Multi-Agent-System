"""Teacher classroom schedule and student timetable routes.

Auth classification:
- GET  /classes/{id}/schedule                     : teacher (owner), admin
- POST/PUT/DELETE /classes/{id}/schedule*         : teacher (owner)
- GET  /schedule/me                              : student
"""

import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from starlette.concurrency import run_in_threadpool

from common.dependencies import require_role
from common.models.learning import User
from common.schemas.response import ApiResponse
from services.teacher_service.app.schemas.schedule import (
    ClassSessionItem,
    ClassSessionPayload,
    PersonalScheduleItem,
    PersonalSchedulePayload,
    ScheduleExceptionItem,
    ScheduleExceptionPayload,
    ScheduleImportPreview,
    ScheduleImportRequest,
    ScheduleImportResult,
    StudentSchedule,
    TeacherSchedule,
)
from services.teacher_service.app.services.classroom_schedule import ClassScheduleManager
from services.teacher_service.app.services.personal_schedule import delete_personal, save_personal
from services.teacher_service.app.services.schedule_import import (
    ScheduleImportError,
    import_rows,
    parse_schedule,
)

router = APIRouter()
manager = ClassScheduleManager()


def _call(function, *args):
    try:
        return function(*args)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/classes/{class_id}/schedule", response_model=ApiResponse[TeacherSchedule])
def teacher_schedule(
    class_id: int, user: User = Depends(require_role("teacher", "admin"))
):
    return ApiResponse(data=_call(manager.teacher_schedule, class_id, user.id, user.role))


@router.post("/classes/{class_id}/schedule", response_model=ApiResponse[ClassSessionItem])
def create_session(
    class_id: int, payload: ClassSessionPayload, user: User = Depends(require_role("teacher"))
):
    return ApiResponse(data=_call(manager.create_session, class_id, user.id, payload))


@router.put(
    "/classes/{class_id}/schedule/{session_id}", response_model=ApiResponse[ClassSessionItem]
)
def update_session(
    class_id: int,
    session_id: int,
    payload: ClassSessionPayload,
    user: User = Depends(require_role("teacher")),
):
    return ApiResponse(data=_call(manager.update_session, session_id, user.id, payload))


@router.delete(
    "/classes/{class_id}/schedule/{session_id}", response_model=ApiResponse[dict]
)
def delete_session(
    class_id: int, session_id: int, user: User = Depends(require_role("teacher"))
):
    return ApiResponse(data=_call(manager.delete_session, session_id, user.id))


@router.post(
    "/classes/{class_id}/schedule/{session_id}/exceptions",
    response_model=ApiResponse[ScheduleExceptionItem],
)
def add_exception(
    class_id: int,
    session_id: int,
    payload: ScheduleExceptionPayload,
    user: User = Depends(require_role("teacher")),
):
    return ApiResponse(data=_call(manager.add_exception, session_id, user.id, payload))


@router.delete(
    "/classes/{class_id}/schedule/exceptions/{exception_id}", response_model=ApiResponse[dict]
)
def delete_exception(
    class_id: int, exception_id: int, user: User = Depends(require_role("teacher"))
):
    return ApiResponse(data=_call(manager.delete_exception, exception_id, user.id))


@router.get("/schedule/me", response_model=ApiResponse[StudentSchedule])
def my_schedule(
    week_start: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    user: User = Depends(require_role("student")),
):
    return ApiResponse(data=_call(manager.student_schedule, user.id, week_start))


@router.post("/schedule/me/personal", response_model=ApiResponse[PersonalScheduleItem])
def create_personal(payload: PersonalSchedulePayload, user: User = Depends(require_role("student"))):
    return ApiResponse(data=_call(save_personal, manager, user.id, payload))


@router.put("/schedule/me/personal/{entry_id}", response_model=ApiResponse[PersonalScheduleItem])
def update_personal(entry_id: int, payload: PersonalSchedulePayload, user: User = Depends(require_role("student"))):
    return ApiResponse(data=_call(save_personal, manager, user.id, payload, entry_id))


@router.delete("/schedule/me/personal/{entry_id}", response_model=ApiResponse[dict])
def remove_personal(entry_id: int, user: User = Depends(require_role("student"))):
    return ApiResponse(data=_call(delete_personal, manager, user.id, entry_id))


@router.post("/schedule/me/import/parse", response_model=ApiResponse[ScheduleImportPreview])
async def parse_schedule_file(
    file: UploadFile | None = File(None),
    text: str | None = Form(None),
    period_times: str | None = Form(None, max_length=1500),
    semester_start: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    user: User = Depends(require_role("student")),
):
    """Parse a timetable upload or pasted/QR-decoded text into a preview."""
    max_upload_bytes = 20 * 1024 * 1024
    if text and text.strip():
        content = text.strip().encode("utf-8")
        file_name = "pasted.txt"
    elif file is not None:
        content = await file.read(max_upload_bytes + 1)
        file_name = file.filename or "schedule"
    else:
        raise HTTPException(status_code=422, detail="请上传课表文件或粘贴课表文本。")
    if len(content) > max_upload_bytes:
        raise HTTPException(status_code=413, detail="内容不能超过 20MB。")
    try:
        times = json.loads(period_times) if period_times else None
        if times is not None and not isinstance(times, dict):
            raise ScheduleImportError("节次时间格式无效。")
        preview = await run_in_threadpool(parse_schedule, file_name, content, semester_start, times)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="节次时间格式无效。") from exc
    except ScheduleImportError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ApiResponse(data=ScheduleImportPreview(**preview), message="课表解析完成，请确认后导入。")


@router.post("/schedule/me/import", response_model=ApiResponse[ScheduleImportResult])
def commit_schedule_import(
    payload: ScheduleImportRequest, user: User = Depends(require_role("student"))
):
    """Write previewed rows into the student's personal schedule."""
    return ApiResponse(
        data=_call(import_rows, manager, user.id, payload.rows, payload.mode),
        message="课表已导入我的课程表。",
    )
