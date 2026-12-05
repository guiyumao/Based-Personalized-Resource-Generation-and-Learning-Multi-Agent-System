"""School catalog: resolve "选了哪所学校" into "该校教务系统在哪".

Two seed files back the directory:

* ``app/data/jw_schools.json`` — the national school list (name, province, level).
  It carries no URLs: a school being listed does not mean its system is onboarded.
* ``app/data/jw_school_portals.json`` — portals that were observed to serve a real
  academic-system login page (see ``jw_portal_probe``). Only rows with a portal
  are ``active``; everything else stays ``pending`` and the UI says so instead of
  asking the student to type a URL.

Students can search but never write a URL. Administrators can onboard a school
(probe its domain, or paste a verified address) from the admin console.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from sqlalchemy import String, cast, or_
from sqlalchemy.orm import Session

from common.models.jw_school import JwSchool, STATUS_ACTIVE, STATUS_DISABLED, STATUS_PENDING
from common.models.learning import AuditLog
from services.teacher_service.app.services import jw_portal_probe

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
NATIONAL_SEED = DATA_DIR / "jw_schools.json"
PORTAL_SEED = DATA_DIR / "jw_school_portals.json"

_STATUS_LABEL = {
    STATUS_ACTIVE: "已收录",
    STATUS_PENDING: "收录中",
    STATUS_DISABLED: "已停用",
}


def normalize(name: str) -> str:
    """Normalize a school name for matching (全角括号/空格/标点/大小写)."""

    return re.sub(r"[\s（）()·、,，\-—_]", "", str(name or "")).strip().lower()


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}


def load_national_seed() -> list[dict]:
    return list(_read_json(NATIONAL_SEED).get("schools") or [])


def load_portal_seed() -> list[dict]:
    return list(_read_json(PORTAL_SEED).get("schools") or [])


def _custom_code(name: str) -> str:
    digest = hashlib.sha1(normalize(name).encode("utf-8")).hexdigest()[:10]
    return f"custom-{digest}"


def seed(db: Session, force: bool = False) -> dict:
    """Load seed files into the catalog. Idempotent; admin edits are preserved.

    Returns a small report so startup logs show what actually happened.
    """

    national = load_national_seed()
    portals = load_portal_seed()
    if not national and not portals:
        return {"inserted": 0, "updated": 0, "skipped": True}

    existing = {row.code: row for row in db.query(JwSchool).all()}
    by_name = {normalize(row.name): row for row in existing.values()}
    inserted = updated = 0

    for item in national:
        name = str(item.get("name") or "").strip()
        code = str(item.get("code") or "").strip() or _custom_code(name)
        if not name:
            continue
        row = existing.get(code) or by_name.get(normalize(name))
        if row is None:
            row = JwSchool(
                code=code,
                name=name,
                short_name=str(item.get("short_name") or ""),
                province=str(item.get("province") or ""),
                city=str(item.get("city") or ""),
                level=str(item.get("level") or ""),
                nature=str(item.get("nature") or ""),
                aliases=list(item.get("aliases") or []),
                status=STATUS_PENDING,
                source="chsi",
            )
            db.add(row)
            existing[row.code] = row
            by_name[normalize(name)] = row
            inserted += 1

    for item in portals:
        name = str(item.get("school") or "").strip()
        base_url = str(item.get("base_url") or "").strip().rstrip("/")
        if not name or not base_url:
            continue
        row = by_name.get(normalize(name))
        if row is None:
            row = JwSchool(
                code=_custom_code(name),
                name=name,
                province=str(item.get("province") or ""),
                aliases=list(item.get("aliases") or []),
                status=STATUS_PENDING,
                source="discovery",
            )
            db.add(row)
            existing[row.code] = row
            by_name[normalize(name)] = row
            inserted += 1
        if row.source == "admin" and not force:
            continue  # never overwrite a hand-curated row behind the operator's back
        row.system_code = str(item.get("system_code") or row.system_code or "generic")
        if item.get("aliases"):
            row.aliases = list(item["aliases"])
        if item.get("short_name") and not row.short_name:
            row.short_name = str(item["short_name"])
        row.base_url = base_url
        row.login_path = str(item.get("login_path") or row.login_path or "/")
        row.status = STATUS_ACTIVE if item.get("status", "verified") == "verified" else row.status
        if item.get("verified_at"):
            try:
                row.verified_at = datetime.fromisoformat(str(item["verified_at"]))
            except ValueError:
                row.verified_at = datetime.utcnow()
        row.verify_note = str(item.get("title") or "")[:300]
        row.source = "discovery"
        updated += 1

    db.commit()
    return {"inserted": inserted, "updated": updated, "total": db.query(JwSchool).count()}


def ensure_seeded() -> dict:
    """Seed once if the catalog is still empty (called on service startup)."""

    from common.db.session import SessionLocal

    with SessionLocal() as db:
        if db.query(JwSchool).count() > 0:
            return {"skipped": True}
        return seed(db)


def _rank(row: JwSchool, keyword: str) -> tuple:
    target = normalize(keyword)
    name = normalize(row.name)
    return (
        0 if row.status == STATUS_ACTIVE else 1,
        0 if name == target else 1,
        0 if name.startswith(target) else 1,
        0 if row.status == STATUS_ACTIVE else 1,
        len(row.name),
        row.name,
    )


def search(
    db: Session,
    keyword: str = "",
    province: str = "",
    status: str = "",
    limit: int = 20,
) -> list[JwSchool]:
    """Search by school name / short name / alias; active schools rank first."""

    query = db.query(JwSchool)
    if status:
        query = query.filter(JwSchool.status == status)
    if province:
        query = query.filter(JwSchool.province == province)
    keyword = str(keyword or "").strip()
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            or_(
                JwSchool.name.like(like),
                JwSchool.short_name.like(like),
                cast(JwSchool.aliases, String).like(like),
                JwSchool.code.like(like),
            )
        )
    rows = query.order_by(JwSchool.name).limit(max(limit * 5, 50)).all()
    if keyword:
        rows.sort(key=lambda row: _rank(row, keyword))
    return rows[: max(1, min(limit, 50))]


def provinces(db: Session) -> list[dict]:
    from sqlalchemy import func

    rows = (
        db.query(JwSchool.province, func.count(JwSchool.code))
        .group_by(JwSchool.province)
        .order_by(JwSchool.province)
        .all()
    )
    return [{"province": province or "其他", "count": count} for province, count in rows]


def get_by_code(db: Session, code: str) -> JwSchool | None:
    return db.get(JwSchool, str(code or "").strip())


def resolve(db: Session, *, code: str = "", name: str = "") -> JwSchool | None:
    """Resolve an explicit code, or a school name/alias typed elsewhere."""

    if code:
        return get_by_code(db, code)
    target = normalize(name)
    if not target:
        return None
    rows = db.query(JwSchool).all()
    for row in rows:
        if normalize(row.name) == target or normalize(row.short_name) == target:
            return row
    for row in rows:
        if any(normalize(alias) == target for alias in (row.aliases or [])):
            return row
    return None


def suggest(db: Session, name: str, limit: int = 5) -> list[JwSchool]:
    target = normalize(name)
    if not target:
        return []
    scored: list[tuple[int, JwSchool]] = []
    for row in db.query(JwSchool).all():
        candidate = normalize(row.name)
        if not candidate:
            continue
        if target in candidate or candidate in target:
            scored.append((abs(len(candidate) - len(target)), row))
    scored.sort(key=lambda item: (item[0], item[1].name))
    return [row for _, row in scored[:limit]]


def request_school(db: Session, name: str, user_id: int | None = None) -> tuple[JwSchool, bool]:
    """Record that a student needs a school onboarded. Returns (row, created)."""

    name = str(name or "").strip()[:120]
    if not name:
        raise ValueError("请填写学校名称")
    row = resolve(db, name=name)
    created = False
    if row is None:
        row = JwSchool(
            code=_custom_code(name),
            name=name,
            status=STATUS_PENDING,
            source="student_request",
        )
        db.add(row)
        created = True
    row.request_count = (row.request_count or 0) + 1
    db.add(
        AuditLog(
            level="INFO",
            event="jw.school.requested",
            actor_user_id=user_id,
            message=f"school={name} code={row.code} created={created}",
        )
    )
    db.commit()
    db.refresh(row)
    return row, created


def save(
    db: Session,
    code: str,
    *,
    base_url: str = "",
    system_code: str = "",
    login_path: str = "",
    status: str = "",
    note: str = "",
    actor_id: int | None = None,
) -> JwSchool:
    """Administrator edit. Marks the row as hand-curated so seeds stop overwriting it."""

    row = get_by_code(db, code)
    if row is None:
        raise ValueError("学校不存在")
    if base_url:
        row.base_url = str(base_url).strip().rstrip("/")
    if login_path:
        row.login_path = str(login_path).strip()
    if system_code:
        if system_code not in jw_portal_probe.SYSTEM_TYPES:
            raise ValueError(f"不支持的教务系统类型：{system_code}")
        row.system_code = system_code
    if status:
        if status not in (STATUS_ACTIVE, STATUS_PENDING, STATUS_DISABLED):
            raise ValueError("状态只能是 active / pending / disabled")
        row.status = status
    if note:
        row.verify_note = str(note)[:300]
    if row.base_url and row.status == STATUS_PENDING:
        row.status = STATUS_ACTIVE
    row.source = "admin"
    db.add(
        AuditLog(
            level="INFO",
            event="jw.school.updated",
            actor_user_id=actor_id,
            message=f"code={row.code} status={row.status} system={row.system_code} url={row.base_url}",
        )
    )
    db.commit()
    db.refresh(row)
    return row


def verify(db: Session, code: str, domain: str = "", actor_id: int | None = None) -> dict:
    """Probe the school's domain and persist the portal when one is found."""

    row = get_by_code(db, code)
    if row is None:
        raise ValueError("学校不存在")
    target = (domain or "").strip().lower()
    if not target and row.base_url:
        target = re.sub(r"^https?://", "", row.base_url).split("/")[0]
    if not target:
        raise ValueError("请提供学校域名（例如 xx.edu.cn）以便探测教务系统")
    result = jw_portal_probe.discover(target)
    if result.get("status") == "verified":
        row.base_url = result["base_url"]
        row.login_path = result["login_path"]
        row.system_code = result["system_code"]
        row.status = STATUS_ACTIVE
        row.verified_at = datetime.utcnow()
        row.source = "discovery"
        row.verify_note = str(result.get("title") or "")[:300]
        message = f"已收录 {row.name}：{result['base_url']}"
    else:
        # A never-configured school stays "收录中"; only an existing (broken)
        # portal is disabled so students stop being sent to a dead address.
        if row.base_url:
            row.status = STATUS_DISABLED
        row.verify_note = str(result.get("reason") or "")[:300]
        message = f"未找到 {row.name} 的教务系统入口：{row.verify_note}"
    db.add(
        AuditLog(
            level="INFO" if result.get("status") == "verified" else "WARNING",
            event="jw.school.verified",
            actor_user_id=actor_id,
            message=f"code={row.code} domain={target} result={result.get('status')}",
        )
    )
    db.commit()
    db.refresh(row)
    return {"school": describe(row), "probe": result, "message": message}


def describe(row: JwSchool) -> dict:
    """Serializable view of one catalog row (used by every API response)."""

    system = row.system_code or ""
    return {
        "code": row.code,
        "name": row.name,
        "short_name": row.short_name,
        "province": row.province,
        "city": row.city,
        "level": row.level,
        "nature": row.nature,
        "system_code": system,
        "system_name": jw_portal_probe.system_name(system) if system else "",
        "portal_url": row.base_url,
        "login_path": row.login_path,
        "status": row.status,
        "status_label": _STATUS_LABEL.get(row.status, row.status),
        "sync_supported": jw_portal_probe.sync_supported(system) if row.status == STATUS_ACTIVE else False,
        "verified_at": row.verified_at.isoformat(timespec="seconds") if row.verified_at else None,
        "verify_note": row.verify_note,
        "request_count": row.request_count or 0,
    }


__all__ = [
    "STATUS_ACTIVE",
    "STATUS_DISABLED",
    "STATUS_PENDING",
    "describe",
    "ensure_seeded",
    "get_by_code",
    "load_national_seed",
    "load_portal_seed",
    "normalize",
    "provinces",
    "request_school",
    "resolve",
    "save",
    "search",
    "seed",
    "suggest",
    "verify",
]
