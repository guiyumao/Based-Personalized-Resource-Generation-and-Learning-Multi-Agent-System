"""Encrypted credentials for direct academic-system (教务系统) timetable sync."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from common.db.base import Base
from common.models.learning import TimestampMixin


class JwAccount(TimestampMixin, Base):
    """One student may bind one account per academic-system provider.

    The student number and password are stored **encrypted at rest** and are
    never exposed through the API (only a masked student number is returned).
    """

    __tablename__ = "jw_accounts"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    provider: Mapped[str] = mapped_column(String(40), primary_key=True)
    # Catalog code of the school whose portal these credentials belong to.
    school_code: Mapped[str] = mapped_column(String(48), default="", index=True, nullable=False)
    school: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    account_enc: Mapped[str] = mapped_column(Text, nullable=False)
    secret_enc: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    last_error: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sync_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )
