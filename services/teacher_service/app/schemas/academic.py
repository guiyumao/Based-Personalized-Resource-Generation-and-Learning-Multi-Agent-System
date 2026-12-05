"""Schemas for a student's academic background settings."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AcademicProfilePayload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    school: str = Field(default="", max_length=120)
    department: str = Field(default="", max_length=120)
    enrollment_year: int | None = Field(default=None, ge=1900, le=2100)


class AcademicProfileItem(AcademicProfilePayload):
    user_id: int
    edit_count: int = 0
    remaining_edits: int = 3
    updated_at: datetime | None = None
