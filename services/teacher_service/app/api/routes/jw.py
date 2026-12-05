"""Student and administrator APIs for the school academic-system catalog."""

from fastapi import APIRouter, Depends, HTTPException, Query

from common.db.session import SessionLocal
from common.dependencies import require_role
from common.models.learning import User
from common.schemas.response import ApiResponse
from services.teacher_service.app.schemas.jw import (
    JwAccountItem,
    JwCaptchaChallenge,
    JwCaptchaRequest,
    JwProviderItem,
    JwSchoolItem,
    JwSchoolPortalResult,
    JwSchoolRequestPayload,
    JwSchoolSavePayload,
    JwSyncPayload,
    JwAccountPayload,
)
from services.teacher_service.app.schemas.schedule import ScheduleImportPreview
from services.teacher_service.app.services import jw_catalog, jw_sync, jw_portal_probe
from services.teacher_service.app.services.jw_providers import (
    JwAuthError,
    JwConfigError,
    JwError,
    JwFetchError,
)

router = APIRouter()
admin_router = APIRouter()


def _call(function, *args):
    """Translate upstream academic-system failures into API errors.

    A rejected upstream credential is *not* an expired platform session: the
    browser treats any 401 on a business call as "log the user out", so it must
    surface as 422 while the student stays signed in.
    """

    try:
        return function(*args)
    except (JwAuthError, JwConfigError, JwFetchError, JwError) as exc:
        status = 503 if isinstance(exc, JwConfigError) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Student
# ---------------------------------------------------------------------------


@router.get("/jw/providers", response_model=ApiResponse[list[JwProviderItem]])
def list_jw_providers(user: User = Depends(require_role("student"))):
    return ApiResponse(data=jw_sync.available_providers())


@router.get("/jw/schools", response_model=ApiResponse[list[JwSchoolItem]])
def search_schools(
    keyword: str | None = Query(default=None, max_length=120),
    province: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=20, ge=1, le=50),
    user: User = Depends(require_role("student")),
):
    """Search the national school catalog. Portal addresses come from the backend."""

    with SessionLocal() as db:
        rows = jw_catalog.search(db, keyword or "", province or "", limit=limit)
        return ApiResponse(data=[JwSchoolItem(**jw_catalog.describe(row)) for row in rows])


@router.get("/jw/schools/provinces", response_model=ApiResponse[list[dict]])
def school_provinces(user: User = Depends(require_role("student"))):
    with SessionLocal() as db:
        return ApiResponse(data=jw_catalog.provinces(db))


@router.post("/jw/schools/request", response_model=ApiResponse[dict])
def request_school(payload: JwSchoolRequestPayload, user: User = Depends(require_role("student"))):
    """Ask for a school to be onboarded — no URL is accepted from the student."""

    with SessionLocal() as db:
        row, created = jw_catalog.request_school(db, payload.school, user.id)
        return ApiResponse(
            data={"code": row.code, "name": row.name, "created": created, "status": row.status},
            message="已提交收录申请，管理员会补齐该校教务系统地址。",
        )


@router.get("/jw/school-portal", response_model=ApiResponse[JwSchoolPortalResult])
def school_portal(
    school: str | None = Query(default=None, max_length=120),
    school_code: str | None = Query(default=None, max_length=48),
    custom_url: str | None = Query(default=None, max_length=500),
    user: User = Depends(require_role("student")),
):
    """Resolve a selected school to *its own* academic-system entry."""

    return ApiResponse(
        data=jw_sync.school_portal(
            user.id, custom_url or "", school or "", school_code or ""
        )
    )


@router.get("/jw/accounts", response_model=ApiResponse[list[JwAccountItem]])
def list_bound_accounts(user: User = Depends(require_role("student"))):
    return ApiResponse(data=jw_sync.account_list(user.id))


@router.post("/jw/captcha", response_model=ApiResponse[JwCaptchaChallenge])
def get_captcha(payload: JwCaptchaRequest, user: User = Depends(require_role("student"))):
    return ApiResponse(
        data=_call(jw_sync.captcha_challenge, payload.school_code or "", payload.provider or ""),
        message="验证码已获取。",
    )


@router.post("/jw/account", response_model=ApiResponse[JwAccountItem])
def bind_account(payload: JwAccountPayload, user: User = Depends(require_role("student"))):
    return ApiResponse(
        data=_call(jw_sync.bind_account, user.id, payload), message="教务系统账号绑定成功。"
    )


@router.delete("/jw/account/{selector}", response_model=ApiResponse[dict])
def unbind_account(selector: str, user: User = Depends(require_role("student"))):
    _call(jw_sync.unbind_account, user.id, selector)
    return ApiResponse(data={"unbound": selector}, message="已解除教务系统账号绑定。")


@router.post("/jw/sync", response_model=ApiResponse[ScheduleImportPreview])
def sync_timetable(payload: JwSyncPayload, user: User = Depends(require_role("student"))):
    return ApiResponse(
        data=_call(jw_sync.sync_preview, user.id, payload),
        message="课表已从教务系统拉取，请确认后导入。",
    )


# ---------------------------------------------------------------------------
# Administrator: maintain the "school -> its academic system" catalog
# ---------------------------------------------------------------------------


@admin_router.get("/jw-catalog/schools", response_model=ApiResponse[list[dict]])
def admin_schools(
    keyword: str | None = Query(default=None, max_length=120),
    province: str | None = Query(default=None, max_length=40),
    status: str | None = Query(default=None, max_length=20),
    limit: int = Query(default=30, ge=1, le=50),
    admin: User = Depends(require_role("admin")),
):
    with SessionLocal() as db:
        rows = jw_catalog.search(db, keyword or "", province or "", status or "", limit)
        return ApiResponse(data=[jw_catalog.describe(row) for row in rows])


@admin_router.get("/jw-catalog/provinces", response_model=ApiResponse[list[dict]])
def admin_provinces(admin: User = Depends(require_role("admin"))):
    with SessionLocal() as db:
        return ApiResponse(data=jw_catalog.provinces(db))


@admin_router.get("/jw-catalog/system-types", response_model=ApiResponse[list[dict]])
def admin_system_types(admin: User = Depends(require_role("admin"))):
    return ApiResponse(
        data=[
            {"code": code, **meta} for code, meta in jw_portal_probe.SYSTEM_TYPES.items()
        ]
    )


@admin_router.put("/jw-catalog/schools/{code}", response_model=ApiResponse[dict])
def admin_update_school(
    code: str, payload: JwSchoolSavePayload, admin: User = Depends(require_role("admin"))
):
    """Set the school's portal by hand. Only verified academic-system URLs belong here."""

    with SessionLocal() as db:
        row = jw_catalog.save(
            db,
            code,
            base_url=payload.base_url or "",
            system_code=payload.system_code or "",
            login_path=payload.login_path or "",
            status=payload.status or "",
            note=payload.note or "",
            actor_id=admin.id,
        )
        return ApiResponse(data=jw_catalog.describe(row), message="已保存该校教务系统配置。")


@admin_router.post("/jw-catalog/schools/{code}/verify", response_model=ApiResponse[dict])
def admin_verify_school(
    code: str,
    domain: str = Query(default="", max_length=160, description="学校主域名，如 xx.edu.cn"),
    admin: User = Depends(require_role("admin")),
):
    """Probe the school's domain and onboard a portal only when a login page answers.

    School homepages and 教务处 news sites are rejected by the prober.
    """

    with SessionLocal() as db:
        return ApiResponse(data=_call(jw_catalog.verify, code, domain, admin.id))
