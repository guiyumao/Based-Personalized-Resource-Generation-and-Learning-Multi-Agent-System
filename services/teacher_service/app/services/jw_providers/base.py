"""Pluggable academic-system adapter contract and shared data types."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from services.teacher_service.app.schemas.jw import JwProviderItem, JwTimetableLesson


class JwError(Exception):
    """Base error for the academic-system integration."""


class JwAuthError(JwError):
    """Credentials were rejected by the upstream system."""


class JwFetchError(JwError):
    """Login worked but the timetable could not be retrieved/parsed."""


class JwConfigError(JwError):
    """The provider is not configured (e.g. missing upstream URL)."""


@dataclass
class JwFetchResult:
    lessons: list[JwTimetableLesson] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    term_label: str = ""


class JwProvider(ABC):
    """A concrete academic-system adapter.

    Implementations must be safe to call from a request thread and must not
    persist credentials themselves; the sync service owns storage.
    """

    code: str = "base"
    name: str = "教务系统"
    school_hint: str = ""
    needs_captcha: bool = False
    enabled: bool = True

    def describe(self) -> JwProviderItem:
        return JwProviderItem(
            code=self.code,
            name=self.name,
            school_hint=self.school_hint,
            needs_captcha=self.needs_captcha,
            enabled=self.enabled,
            note=self.setup_hint(),
        )

    def setup_hint(self) -> str:
        return ""

    @abstractmethod
    def verify(
        self,
        account: str,
        password: str,
        captcha: str | None = None,
        session_token: str | None = None,
    ) -> None:
        """Check credentials against the upstream system; raise JwAuthError on failure."""

    @abstractmethod
    def fetch(
        self,
        account: str,
        password: str,
        semester_start: str,
        captcha: str | None = None,
        session_token: str | None = None,
    ) -> JwFetchResult:
        """Return the student's timetable for the semester starting on ``semester_start`` (a Monday)."""

    def prepare_captcha(self) -> dict | None:
        """Optional: return a captcha challenge ``{token, image_data_url}`` for login."""

        return None


_WEEKDAY_CHARS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "日": 7, "天": 7}


def weekday_from_text(value: str) -> int | None:
    text = str(value or "").strip()
    if text.isdigit() and 1 <= int(text) <= 7:
        return int(text)
    for token, number in _WEEKDAY_CHARS.items():
        if f"周{token}" in text or f"星期{token}" in text or f"礼拜{token}" in text:
            return number
    return None
