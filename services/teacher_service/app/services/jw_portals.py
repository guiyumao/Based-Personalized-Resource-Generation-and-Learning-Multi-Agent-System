"""Resolve a student's school into its academic-system (教务系统) portal.

The address always comes from the school catalog — a student never supplies a
URL. What the UI needs to know is only:

* which school the row matched,
* whether that school's system is already onboarded (``active``) or still being
  onboarded (``pending``),
* the jump target when it is onboarded, and
* the nearest catalog candidates when the name did not match exactly.

A typed-in URL cannot become a jump target: sending students to an arbitrary
address is exactly the phishing pattern this design avoids.
"""

from __future__ import annotations

from common.db.session import SessionLocal
from services.teacher_service.app.schemas.jw import (
    JwPortal,
    JwSchoolItem,
    JwSchoolPortalResult,
)
from services.teacher_service.app.services import jw_catalog

_HINT_ACTIVE = "点击「前往教务系统」在新标签页登录，查看课表后回到本系统导入。"
_HINT_PENDING = "该校教务系统地址正在收录中（已登记需求），可先用「文件导入」上传课表。"
_HINT_UNKNOWN = "目录里没有匹配到这所学校，请检查校名，或提交收录申请。"
_IGNORED_CUSTOM_URL = "为保证安全，教务系统地址由后台目录统一维护，不接受手动填写的网址。"


def _item(row) -> JwSchoolItem:
    payload = jw_catalog.describe(row)
    return JwSchoolItem(
        code=payload["code"],
        name=payload["name"],
        short_name=payload["short_name"],
        province=payload["province"],
        level=payload["level"],
        system_code=payload["system_code"],
        system_name=payload["system_name"],
        status=payload["status"],
        status_label=payload["status_label"],
        sync_supported=payload["sync_supported"],
        portal_url=payload["portal_url"],
    )


def resolve_school_portal(
    school: str = "", custom_url: str = "", school_code: str = ""
) -> JwSchoolPortalResult:
    """Resolve a school name/code into its catalog portal.

    ``custom_url`` is accepted for backward compatibility and deliberately
    ignored: arbitrary URLs must not be turned into jump targets.
    """

    school = str(school or "").strip()
    school_code = str(school_code or "").strip()
    extra_hint = f" {_IGNORED_CUSTOM_URL}" if str(custom_url or "").strip() else ""

    with SessionLocal() as db:
        row = jw_catalog.resolve(db, code=school_code, name=school)
        if row is None:
            candidates = [_item(item) for item in jw_catalog.suggest(db, school, limit=5)] if school else []
            return JwSchoolPortalResult(
                school=school,
                school_code=school_code,
                matched=False,
                status="unknown",
                portal=None,
                candidates=candidates,
                hint=_HINT_UNKNOWN + extra_hint,
                can_request=bool(school),
            )

        payload = jw_catalog.describe(row)
        if payload["status"] == jw_catalog.STATUS_ACTIVE and payload["portal_url"]:
            url = payload["portal_url"].rstrip("/") + (payload["login_path"] or "")
            portal = JwPortal(
                school=payload["name"],
                school_code=payload["code"],
                system_name=payload["system_name"] or "教务管理系统",
                system_code=payload["system_code"],
                url=url,
                note=payload["verify_note"],
                status=payload["status"],
                sync_supported=payload["sync_supported"],
                matched_by="admin" if row.source == "admin" else "catalog",
            )
            return JwSchoolPortalResult(
                school=payload["name"],
                school_code=payload["code"],
                matched=True,
                status=payload["status"],
                portal=portal,
                hint=_HINT_ACTIVE + extra_hint,
                can_request=False,
            )

        return JwSchoolPortalResult(
            school=payload["name"],
            school_code=payload["code"],
            matched=True,
            status=payload["status"],
            portal=None,
            hint=_HINT_PENDING + extra_hint,
            can_request=payload["status"] != jw_catalog.STATUS_DISABLED,
        )


__all__ = ["resolve_school_portal"]
