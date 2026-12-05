"""Student academic background APIs used by the timetable import flow."""

from fastapi import APIRouter, Depends, HTTPException

from common.db.session import SessionLocal
from common.dependencies import require_role
from common.models.learning import User
from common.models.student_academic import StudentAcademicProfile
from common.schemas.response import ApiResponse
from services.teacher_service.app.schemas.academic import AcademicProfileItem, AcademicProfilePayload

router = APIRouter(prefix="/learning")
MAX_EDITS = 3


def _item(profile: StudentAcademicProfile | None, user_id: int) -> AcademicProfileItem:
    if profile is None:
        return AcademicProfileItem(user_id=user_id, school="", department="", enrollment_year=None)
    return AcademicProfileItem(
        user_id=user_id,
        school=profile.school,
        department=profile.department,
        enrollment_year=profile.enrollment_year,
        edit_count=profile.edit_count or 0,
        remaining_edits=max(0, MAX_EDITS - (profile.edit_count or 0)),
        updated_at=profile.updated_at,
    )


@router.get("/profile/academic", response_model=ApiResponse[AcademicProfileItem])
def get_academic_profile(user: User = Depends(require_role("student"))):
    with SessionLocal() as db:
        return ApiResponse(data=_item(db.get(StudentAcademicProfile, user.id), user.id))


@router.put("/profile/academic", response_model=ApiResponse[AcademicProfileItem])
def update_academic_profile(
    payload: AcademicProfilePayload, user: User = Depends(require_role("student"))
):
    with SessionLocal() as db:
        profile = db.get(StudentAcademicProfile, user.id)
        if profile is None:
            profile = StudentAcademicProfile(user_id=user.id)
            db.add(profile)
        changed = (
            profile.school != payload.school
            or profile.department != payload.department
            or profile.enrollment_year != payload.enrollment_year
        )
        if changed:
            if (profile.edit_count or 0) >= MAX_EDITS:
                raise HTTPException(status_code=409, detail="学校信息只能更改 3 次，剩余次数已用完。")
            profile.school = payload.school
            profile.department = payload.department
            profile.enrollment_year = payload.enrollment_year
            profile.edit_count = (profile.edit_count or 0) + 1
        db.commit()
        db.refresh(profile)
        return ApiResponse(
            data=_item(profile, user.id),
            message="基础信息已保存。" if changed else "基础信息未变化，未消耗修改次数。",
        )
