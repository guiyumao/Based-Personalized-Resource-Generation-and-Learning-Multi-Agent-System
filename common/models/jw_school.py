"""National directory of schools and their academic-system (教务系统) portals.

Students never type a portal URL. They pick their school from this catalog and
the backend resolves the address, the vendor/system flavor, and whether the
platform can pull a timetable directly (or only offer a one-click jump).

Rows are seeded from ``app/data/jw_schools.json`` (the national school list) and
``app/data/jw_school_portals.json`` (portals verified against the live login
page by ``scripts/jw_catalog_discover.py``). Administrators can also edit rows
at runtime; ``source`` records where the current values came from.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from common.db.base import Base
from common.models.learning import TimestampMixin

STATUS_ACTIVE = "active"
STATUS_PENDING = "pending"
STATUS_DISABLED = "disabled"


class JwSchool(TimestampMixin, Base):
    __tablename__ = "jw_schools"

    # ``cn-<school_id>`` for the national list, ``custom-<slug>`` for additions.
    code: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    short_name: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    province: Mapped[str] = mapped_column(String(40), default="", index=True, nullable=False)
    city: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    level: Mapped[str] = mapped_column(String(20), default="", nullable=False)  # 本科 / 专科
    nature: Mapped[str] = mapped_column(String(20), default="", nullable=False)  # 公办 / 民办

    # Portal configuration resolved by the backend.
    system_code: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    base_url: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    login_path: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    aliases: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    status: Mapped[str] = mapped_column(String(20), default=STATUS_PENDING, nullable=False)
    source: Mapped[str] = mapped_column(String(20), default="chsi", nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    verify_note: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    # How many students asked for this school to be onboarded.
    request_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )
