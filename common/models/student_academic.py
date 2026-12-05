"""Student academic background used by the timetable import experience."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from common.db.base import Base
from common.models.learning import TimestampMixin


class StudentAcademicProfile(TimestampMixin, Base):
    """School / department / enrollment year with a limited edit budget."""

    __tablename__ = "student_academic_profiles"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    school: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    department: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    enrollment_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    edit_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        server_default=text("CURRENT_TIMESTAMP"),
    )
