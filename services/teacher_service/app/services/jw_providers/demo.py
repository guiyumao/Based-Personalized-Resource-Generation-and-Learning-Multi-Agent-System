"""Deterministic offline adapter used for demos and end-to-end verification.

It behaves like a real upstream: credentials are "checked" and a timetable is
returned, but everything is local so the whole flow can be exercised without a
school account. The generated timetable is stable for a given student number.
"""

from __future__ import annotations

import hashlib
from datetime import date, timedelta

from services.teacher_service.app.schemas.jw import JwTimetableLesson
from services.teacher_service.app.services.jw_providers.base import JwFetchResult, JwProvider

_COURSES = [
    ("高等数学", "教三101", "offline"),
    ("线性代数", "教二204", "offline"),
    ("数据结构", "信息楼305", "offline"),
    ("操作系统", "信息楼402", "offline"),
    ("大学英语", "外语楼110", "offline"),
    ("马克思主义基本原理", "文科楼201", "offline"),
    ("概率论与数理统计", "教三118", "offline"),
    ("计算机网络", "信息楼308", "online"),
]
_PERIODS = [
    ("08:00", "09:30"), ("10:00", "11:30"), ("14:00", "15:30"),
    ("16:00", "17:30"), ("19:00", "20:30"),
]


def _seed(account: str) -> int:
    return int.from_bytes(hashlib.sha256(account.strip().encode("utf-8")).digest()[:8], "big")


class DemoJwProvider(JwProvider):
    code = "demo"
    name = "演示教务系统"
    school_hint = "本地演示（无需学校账号，学号任意、密码至少 4 位）"
    needs_captcha = False

    def setup_hint(self) -> str:
        return "用于体验完整对接流程，数据为本地生成的固定课表。"

    def verify(
        self,
        account: str,
        password: str,
        captcha: str | None = None,
        session_token: str | None = None,
    ) -> None:
        if not account or not str(account).strip():
            from services.teacher_service.app.services.jw_providers.base import JwAuthError
            raise JwAuthError("请输入学号。")
        if not password or len(str(password)) < 4:
            from services.teacher_service.app.services.jw_providers.base import JwAuthError
            raise JwAuthError("演示账号密码至少 4 位。")

    def fetch(
        self,
        account: str,
        password: str,
        semester_start: str,
        captcha: str | None = None,
        session_token: str | None = None,
    ) -> JwFetchResult:
        self.verify(account, password, captcha)
        monday = date.fromisoformat(semester_start)
        seed = _seed(account)
        lessons: list[JwTimetableLesson] = []
        # Pick 6 courses deterministically, spread across weekdays 1-5.
        for index in range(6):
            course, room, mode = _COURSES[(seed + index * 3) % len(_COURSES)]
            start, end = _PERIODS[(seed // (index + 1)) % len(_PERIODS)]
            weekday = 1 + ((seed // 7) + index) % 5
            offset_weeks = (seed + index) % 2  # a couple of courses start in week 2
            lessons.append(
                JwTimetableLesson(
                    topic=course,
                    weekday=weekday,
                    start_time=start,
                    end_time=end,
                    week_start=(monday + timedelta(weeks=offset_weeks)).isoformat(),
                    week_end=(monday + timedelta(weeks=15)).isoformat(),
                    location=room,
                    mode=mode,
                )
            )
        return JwFetchResult(
            lessons=lessons,
            warnings=["演示教务系统返回的是本地生成的固定课表，仅用于体验对接流程。"],
            term_label=f"{monday.year} 学年",
        )
