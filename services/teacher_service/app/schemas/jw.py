"""Schemas for direct academic-system (教务系统) timetable sync."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from services.teacher_service.app.schemas.schedule import DATE_PATTERN


class JwProviderItem(BaseModel):
    code: str
    name: str
    school_hint: str = ""
    needs_captcha: bool = False
    enabled: bool = True
    note: str = ""


class JwSchoolItem(BaseModel):
    """One row of the national school catalog as shown to a student."""

    code: str
    name: str
    short_name: str = ""
    province: str = ""
    level: str = ""
    system_code: str = ""
    system_name: str = ""
    status: str = "pending"
    status_label: str = ""
    sync_supported: bool = False
    portal_url: str = ""


class JwPortal(BaseModel):
    """The academic-system entry the backend resolved for a school."""

    school: str
    school_code: str = ""
    system_name: str
    system_code: str = ""
    url: str
    note: str = ""
    status: str = "active"
    sync_supported: bool = False
    matched_by: str = "catalog"  # catalog | alias | admin


class JwSchoolPortalResult(BaseModel):
    """Resolution of a school into its academic-system entry."""

    school: str = ""
    school_code: str = ""
    matched: bool = False
    status: str = "unknown"  # active | pending | disabled | unknown
    portal: JwPortal | None = None
    candidates: list[JwSchoolItem] = []
    hint: str = ""
    can_request: bool = False


class JwTimetableLesson(BaseModel):
    topic: str = Field(min_length=1, max_length=160)
    weekday: int = Field(ge=1, le=7)
    start_time: str
    end_time: str
    week_start: str
    week_end: str
    location: str = Field(default="", max_length=160)
    mode: Literal["offline", "online"] = "offline"

    @field_validator("week_start", "week_end")
    @classmethod
    def valid_date(cls, value: str) -> str:
        if not DATE_PATTERN.match(value):
            raise ValueError("日期格式必须为 YYYY-MM-DD")
        return value


class JwCaptchaChallenge(BaseModel):
    token: str
    image_data_url: str
    provider: str


class JwCaptchaRequest(BaseModel):
    provider: str | None = Field(default=None, max_length=40)
    school_code: str | None = Field(default=None, max_length=48)


class JwAccountPayload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # The student picks a school; the backend derives the portal and the adapter.
    # ``provider=demo`` remains for the built-in demo adapter only.
    school_code: str | None = Field(default=None, max_length=48, description="学校目录 code")
    provider: str | None = Field(default=None, max_length=40)
    account: str = Field(min_length=1, max_length=120, description="学号 / 用户名")
    password: str = Field(min_length=1, max_length=200)
    captcha: str | None = Field(default=None, max_length=40)
    session_token: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def require_school_or_demo(self):
        if not self.school_code and (self.provider or "demo") != "demo":
            raise ValueError("请从学校目录中选择学校")
        return self


class JwAccountItem(BaseModel):
    provider: str
    provider_name: str
    school_code: str = ""
    school: str
    system_name: str = ""
    portal_url: str = ""
    account_masked: str
    status: str
    last_error: str = ""
    last_sync_at: datetime | None = None
    sync_count: int = 0


class JwSyncPayload(BaseModel):
    school_code: str | None = Field(default=None, max_length=48, description="学校目录 code")
    provider: str | None = Field(default=None, max_length=40)
    semester_start: str = Field(description="学期第一周的周一 YYYY-MM-DD")

    @field_validator("semester_start")
    @classmethod
    def valid_date(cls, value: str) -> str:
        if not DATE_PATTERN.match(value):
            raise ValueError("学期第一周日期格式必须为 YYYY-MM-DD")
        return value


class JwSchoolRequestPayload(BaseModel):
    """A student asking for a school that is not onboarded yet."""

    model_config = ConfigDict(str_strip_whitespace=True)

    school: str = Field(min_length=2, max_length=120)


class JwSchoolSavePayload(BaseModel):
    """Administrator onboarding / correction of one school."""

    model_config = ConfigDict(str_strip_whitespace=True)

    base_url: str | None = Field(default=None, max_length=300)
    login_path: str | None = Field(default=None, max_length=200)
    system_code: str | None = Field(default=None, max_length=40)
    status: Literal["active", "pending", "disabled"] | None = None
    note: str | None = Field(default=None, max_length=300)
