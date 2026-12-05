"""Read weekday-column PDFs where class cells contain period and week ranges."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

from pypdf import PdfReader

_WEEKDAYS = {f"{prefix}{day}": i for i, day in enumerate("一二三四五六日", 1) for prefix in ("星期", "周")}
_WEEKDAYS.update({"星期天": 7, "周天": 7})
_PERIOD = re.compile(r"^[（(](\d{1,2})(?:\s*[-－—~至]\s*(\d{1,2}))?\s*节[）)]")
_WEEK_SPAN = re.compile(r"(?:第\s*)?(\d{1,2})(?:\s*[-－—~至]\s*(\d{1,2}))?\s*周?(?:\s*[（(]([单双])周?[）)])?")


@dataclass(frozen=True)
class GridCourse:
    weekday: int
    topic: str
    first_period: int
    last_period: int
    first_week: int
    last_week: int
    location: str


def _week_spans(value: str) -> list[tuple[int, int]]:
    spans = []
    for part in re.split(r"[,，、;；]", value):
        match = _WEEK_SPAN.fullmatch(part.strip())
        if not match:
            return []
        first, last, parity = match.groups()
        start, end = int(first), int(last or first)
        if not 1 <= start <= end <= 30:
            return []
        if parity:
            spans.extend((week, week) for week in range(start, end + 1) if week % 2 == (parity == "单"))
        else:
            spans.append((start, end))
    return spans


def read_weekday_grid(reader: PdfReader) -> tuple[list[GridCourse], int] | None:
    columns: dict[int, list[tuple[int, float, str]]] = defaultdict(list)
    headings: list[tuple[float, int]] = []
    for index, page in enumerate(reader.pages):
        fragments: list[tuple[float, float, str]] = []

        def collect(text, _cm, tm, _font, _size):
            text = text.strip()
            if text:
                fragments.append((float(tm[4]), float(tm[5]), text))

        page.extract_text(visitor_text=collect)
        found = [(x, y, _WEEKDAYS[value]) for x, y, value in fragments if value in _WEEKDAYS]
        header_y = None
        if len({day for _, _, day in found}) >= 5:
            header_y = max(y for _, y, _ in found)
            headings = sorted((x, day) for x, y, day in found if abs(y - header_y) <= 2)
        if len(headings) < 5:
            continue
        step = min(b[0] - a[0] for a, b in zip(headings, headings[1:]))
        if step <= 0:
            continue
        for x, y, value in fragments:
            if header_y is not None and y >= header_y:
                continue
            if not headings[0][0] - step / 2 <= x < headings[-1][0] + step / 2:
                continue
            _, day = min(headings, key=lambda item: abs(item[0] - x))
            columns[day].append((index, y, value))

    courses: list[GridCourse] = []
    issues = 0
    for day, fragments in sorted(columns.items()):
        lines = sorted(fragments, key=lambda item: (item[0], -item[1]))
        used_until = 0
        for i, (page, y, text) in enumerate(lines):
            periods = _PERIOD.match(text)
            if not periods:
                continue
            start = i
            while start > used_until:
                p, pos, value = lines[start - 1]
                next_p, next_pos, _ = lines[start]
                if "/" in value or (p == next_p and not 0 <= pos - next_pos <= 14):
                    break
                start -= 1
            end = i + 1
            prev_y = y
            while end < len(lines):
                p, pos, value = lines[end]
                if p != page or not 0 <= prev_y - pos <= 12.6 or _PERIOD.match(value):
                    break
                prev_y = pos
                end += 1
            used_until = end
            title = "".join(value for _, _, value in lines[start:i]).strip()
            details = text[periods.end():] + "".join(value for _, _, value in lines[i + 1:end])
            weeks = _week_spans(details.split("/", 1)[0])
            location = re.search(r"(?:场地|地点|教室)[:：]([^/]+)", details)
            first, last = int(periods[1]), int(periods[2] or periods[1])
            if not title or not weeks or not 1 <= first <= last <= 24:
                issues += 1
                continue
            courses.extend(
                GridCourse(day, title, first, last, a, b, location[1].strip() if location else "")
                for a, b in weeks
            )
    return (list(dict.fromkeys(courses)), issues) if courses or issues else None
