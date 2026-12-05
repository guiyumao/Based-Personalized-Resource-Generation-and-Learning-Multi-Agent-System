"""Orchestration for academic-system account binding and timetable sync."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.exc import SQLAlchemyError

from common.db.session import SessionLocal
from common.models.jw_account import JwAccount
from common.models.jw_school import JwSchool, STATUS_ACTIVE
from common.models.student_academic import StudentAcademicProfile
from services.teacher_service.app.schemas.jw import (
    JwAccountItem,
    JwCaptchaChallenge,
    JwProviderItem,
    JwSchoolPortalResult,
    JwSyncPayload,
)
from services.teacher_service.app.schemas.schedule import (
    ScheduleImportPreview,
    ScheduleImportRow,
)
from services.teacher_service.app.services import jw_catalog, jw_crypto, jw_portals
from services.teacher_service.app.services.jw_providers import (
    JwAuthError,
    JwConfigError,
    JwError,
    JwFetchError,
    JwFetchResult,
    JwProvider,
    get_provider,
    list_providers,
    provider_for_school,
)


def available_providers() -> list[JwProviderItem]:
    return [provider.describe() for provider in list_providers()]


def school_portal(
    user_id: int,
    custom_url: str = "",
    school_override: str = "",
    school_code: str = "",
) -> JwSchoolPortalResult:
    """Resolve the student's school, or the one currently selected in the form.

    ``custom_url`` is ignored: portal addresses come from the catalog only.
    """

    school = str(school_override or "").strip()
    if not school and not school_code:
        with SessionLocal() as db:
            profile = db.get(StudentAcademicProfile, user_id)
            school = (profile.school if profile else "") or ""
    return jw_portals.resolve_school_portal(school, custom_url, school_code)


def _school_or_error(db, school_code: str):
    school = jw_catalog.get_by_code(db, school_code)
    if school is None:
        raise JwConfigError("学校不在目录中，请从学校列表重新选择。")
    if school.status != STATUS_ACTIVE or not school.base_url:
        raise JwConfigError("该校教务系统地址正在收录中，暂时无法直连；可先用一键跳转或文件导入。")
    return school


def _resolve_provider(db, *, school_code: str = "", provider_code: str = "") -> tuple[JwProvider, JwSchool | None]:
    """Return (adapter, school row). Demo uses the legacy provider selector."""

    if provider_code:
        provider = get_provider(provider_code)
        if provider is None or not provider.enabled:
            raise JwConfigError("不支持的教务系统类型。")
        return provider, None
    if not school_code:
        raise JwConfigError("请先从学校目录中选择学校。")
    school = _school_or_error(db, school_code)
    provider = provider_for_school(school)
    if provider is None:
        system_name = jw_catalog.describe(school)["system_name"]
        raise JwConfigError(
            f"{school.name} 的（{system_name or '教务系统'}）"
            "暂不支持服务端取课表，请用一键跳转或文件导入。"
        )
    return provider, school


def captcha_challenge(school_code: str = "", provider_code: str = "") -> JwCaptchaChallenge:
    with SessionLocal() as db:
        provider, _ = _resolve_provider(db, school_code=school_code, provider_code=provider_code)
    challenge = provider.prepare_captcha()
    if not challenge:
        raise JwFetchError("该教务系统不需要验证码，请直接绑定。")
    return JwCaptchaChallenge(**challenge)


def bind_account(user_id: int, payload) -> JwAccountItem:
    with SessionLocal() as db:
        provider, school = _resolve_provider(
            db,
            school_code=payload.school_code or "",
            provider_code=payload.provider or "",
        )
    account = payload.account.strip()
    password = payload.password
    # Verify against upstream before persisting anything.
    provider.verify(account, password, payload.captcha, payload.session_token)
    return _persist_account(user_id, provider, account, password, school)


def unbind_account(user_id: int, selector: str) -> None:
    """Unbind by provider code (``demo``) or by catalog school code."""

    with SessionLocal() as db:
        provider = get_provider(selector)
        school = None if provider else jw_catalog.get_by_code(db, selector)
        if provider:
            code = provider.code
        elif school is not None and school.system_code in ("zhengfang_xtgl", "zhengfang_legacy"):
            code = "zhengfang"
        else:
            raise JwConfigError("不支持的教务系统类型。")
        row = db.get(JwAccount, (user_id, code))
        if row is not None and school is not None and row.school_code and row.school_code != school.code:
            raise JwConfigError("绑定记录与所选学校不一致，请刷新后重试。")
        if row is not None:
            db.delete(row)
            db.commit()


def account_list(user_id: int) -> list[JwAccountItem]:
    with SessionLocal() as db:
        rows = db.query(JwAccount).filter(JwAccount.user_id == user_id).all()
        return [_to_item(db, row) for row in rows]


def sync_preview(user_id: int, payload: JwSyncPayload) -> ScheduleImportPreview:
    """Fetch the timetable with stored credentials and return an editable preview.

    The binding is resolved from stored data (not from user input) so a student
    cannot point another school's credentials at this flow.
    """

    with SessionLocal() as db:
        bound = None
        if payload.provider:
            bound = db.query(JwAccount).filter(
                JwAccount.user_id == user_id,
                JwAccount.provider == payload.provider,
            ).first()
        if bound is None and payload.school_code:
            school_row = jw_catalog.get_by_code(db, payload.school_code)
            if school_row is not None:
                bound = db.query(JwAccount).filter(
                    JwAccount.user_id == user_id,
                    JwAccount.school_code == school_row.code,
                ).first()
        if bound is None:
            raise JwAuthError("尚未绑定该教务系统账号，请先绑定。")
        school = db.get(JwSchool, bound.school_code) if bound.school_code else None
        provider, _ = _resolve_provider(
            db,
            school_code=bound.school_code or "",
            provider_code="demo" if bound.provider == "demo" else "",
        )
        try:
            account = jw_crypto.decrypt(bound.account_enc)
            password = jw_crypto.decrypt(bound.secret_enc)
        except ValueError:
            bound.status = "error"
            bound.last_error = "凭证已失效"
            db.commit()
            raise
    try:
        result: JwFetchResult = provider.fetch(account, password, payload.semester_start)
    except (JwAuthError, JwFetchError) as exc:
        _mark(user_id, provider.code, str(exc))
        raise
    _mark_success(user_id, provider.code)
    return _to_preview(provider, result, payload.semester_start, school)


def _to_preview(
    provider: JwProvider, result: JwFetchResult, semester_start: str, school=None
) -> ScheduleImportPreview:
    rows: list[ScheduleImportRow] = []
    issues = []
    for index, lesson in enumerate(result.lessons, start=1):
        try:
            rows.append(ScheduleImportRow(**lesson.model_dump(), source_row=index))
        except Exception as exc:  # defensive: one bad upstream row cannot block the rest
            issues.append({"row": index, "reason": str(exc), "raw": {"课程": lesson.topic}})
    warnings = list(result.warnings)
    if issues:
        warnings.append(f"{len(issues)} 条课程数据异常，已跳过。")
    if not rows:
        raise JwFetchError("教务系统没有返回可导入的课程。")
    source = school.name if school is not None else provider.name
    return ScheduleImportPreview(
        file_name=f"{source}-同步",
        file_type="jw",
        headers=["课程名称", "星期", "开始时间", "结束时间", "开始日期", "结束日期", "地点", "方式"],
        rows=rows,
        issues=issues,
        warnings=warnings,
        semester_start=semester_start,
    )


def _persist_account(
    user_id: int, provider: JwProvider, account: str, password: str, school=None
) -> JwAccountItem:
    try:
        with SessionLocal() as db:
            row = db.get(JwAccount, (user_id, provider.code))
            if row is None:
                row = JwAccount(user_id=user_id, provider=provider.code)
                db.add(row)
            school_name = school.name if school is not None else (
                provider.school_hint or provider.name
            )
            row.school_code = school.code if school is not None else ""
            row.school = school_name
            row.account_enc = jw_crypto.encrypt(account)
            row.secret_enc = jw_crypto.encrypt(password)
            row.status = "active"
            row.last_error = ""
            db.commit()
            db.refresh(row)
            return _to_item(db, row)
    except SQLAlchemyError as exc:
        raise JwFetchError(f"保存账号失败：{exc}") from exc


def _require_provider(code: str) -> JwProvider:
    provider = get_provider(code)
    if provider is None:
        raise JwConfigError("不支持的教务系统类型。")
    return provider


def _mark(user_id: int, provider_code: str, error: str) -> None:
    with SessionLocal() as db:
        row = db.get(JwAccount, (user_id, provider_code))
        if row is not None:
            row.status = "error"
            row.last_error = error[:500]
            db.commit()


def _mark_success(user_id: int, provider_code: str) -> None:
    with SessionLocal() as db:
        row = db.get(JwAccount, (user_id, provider_code))
        if row is not None:
            row.status = "active"
            row.last_error = ""
            row.last_sync_at = datetime.now(timezone.utc).replace(tzinfo=None)
            row.sync_count = (row.sync_count or 0) + 1
            db.commit()


def _to_item(db, row: JwAccount) -> JwAccountItem:
    provider = get_provider(row.provider)
    school = jw_catalog.get_by_code(db, row.school_code) if row.school_code else None
    try:
        masked = jw_crypto.mask(jw_crypto.decrypt(row.account_enc))
    except ValueError:
        masked = "****"
    details = jw_catalog.describe(school) if school is not None else {}
    return JwAccountItem(
        provider=row.provider,
        provider_name=provider.name if provider else row.provider,
        school_code=row.school_code or "",
        school=row.school or details.get("name", ""),
        system_name=details.get("system_name", ""),
        portal_url=details.get("portal_url", ""),
        account_masked=masked,
        status=row.status,
        last_error=row.last_error or "",
        last_sync_at=row.last_sync_at,
        sync_count=row.sync_count or 0,
    )


__all__ = [
    "JwAuthError", "JwConfigError", "JwError", "JwFetchError",
    "available_providers", "school_portal", "captcha_challenge", "bind_account",
    "unbind_account", "account_list", "sync_preview",
]
