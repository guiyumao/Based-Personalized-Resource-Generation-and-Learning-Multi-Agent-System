"""Parse and import a student's personal timetable from file uploads.

The tabular readers are shared with the transcript importer so merged cells,
legacy .xls files and untrusted XML get the same hardened treatment.
"""

from __future__ import annotations

import io
import re
import zipfile
from datetime import date, datetime, time as clock_time, timedelta
from typing import Any

from pydantic import ValidationError
from pypdf import PdfReader

from common.db.session import SessionLocal
from common.models.checkin import PersonalSchedule
from services.evaluation_service.app.services.transcript_parser import (
    TranscriptParseError,
    _parse_csv,
    _parse_docx,
    _parse_xls,
    _parse_xlsx,
)
from services.teacher_service.app.schemas.schedule import (
    PersonalScheduleItem,
    PersonalSchedulePayload,
    ScheduleImportIssue,
    ScheduleImportPreview,
    ScheduleImportResult,
    ScheduleImportRow,
)
from services.teacher_service.app.services.personal_schedule import _rooms
from services.teacher_service.app.services.schedule_grid_pdf import read_weekday_grid

MAX_IMPORT_ROWS = 200
MAX_PDF_PAGES = 30
MAX_WORD_XML_BYTES = 8 * 1024 * 1024

FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "topic": ("课程名称", "课程名", "课程", "科目", "课名", "名称", "course", "subject", "name"),
    "weekday": ("星期", "周几", "上课日", "weekday", "dayofweek", "day"),
    "time": ("上课时间", "时间", "节次时间", "time", "period"),
    "start_time": ("开始时间", "起始时间", "上课开始", "开始", "starttime", "start", "begin"),
    "end_time": ("结束时间", "终止时间", "下课时间", "结束", "endtime", "end", "finish"),
    "week_range": ("教学周", "周次", "上课周", "周数", "weeks", "week", "range"),
    "week_start": ("开始日期", "起始日期", "教学周开始", "学期开始", "startdate", "weekstart"),
    "week_end": ("结束日期", "终止日期", "教学周结束", "学期结束", "enddate", "weekend"),
    "location": ("地点", "教室", "上课地点", "location", "room", "place"),
    "mode": ("上课方式", "授课方式", "方式", "mode"),
}

WEEKDAY_TOKENS = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "日": 7, "天": 7,
    "mon": 1, "monday": 1, "tue": 2, "tues": 2, "tuesday": 2,
    "wed": 3, "wednesday": 3, "thu": 4, "thur": 4, "thurs": 4, "thursday": 4,
    "fri": 5, "friday": 5, "sat": 6, "saturday": 6, "sun": 7, "sunday": 7,
}


class ScheduleImportError(ValueError):
    """Raised when a file cannot produce a usable timetable preview."""


def _clean(value: Any) -> str:
    return re.sub(r"[\s_\-:：()（）]", "", str(value).strip().lower())


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, clock_time):
        return value.strftime("%H:%M")
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def map_fields(headers: list[str]) -> dict[str, str | None]:
    """Bind semantic timetable fields to the uploaded sheet's headers."""
    cleaned = {header: _clean(header) for header in headers}
    mapping: dict[str, str | None] = {}
    for field, aliases in FIELD_ALIASES.items():
        hit = next((header for header, text in cleaned.items() if text in aliases), None)
        if hit is None:
            hit = next(
                (
                    header
                    for header, text in cleaned.items()
                    if text and any(alias in text for alias in aliases if len(alias) >= 2)
                ),
                None,
            )
        mapping[field] = hit
    return mapping


def _find_table(matrix: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    candidates: list[tuple[int, int, list[str]]] = []
    for index, row in enumerate(matrix[:30]):
        hits = sum(1 for cell in row if _clean(cell) in {a for aliases in FIELD_ALIASES.values() for a in aliases})
        if hits >= 2:
            candidates.append((hits, index, row))
    if not candidates:
        raise ScheduleImportError("未找到课表表头。请包含「课程名称 / 星期 / 上课时间」等列，或使用页面提供的模板。")
    _, header_index, header = max(candidates, key=lambda item: (item[0], -item[1]))
    headers = [cell.strip() or f"列{index + 1}" for index, cell in enumerate(header)]
    return headers, [row for row in matrix[header_index + 1 :] if any(str(cell).strip() for cell in row)]


def _read_pdf_timetable(content: bytes) -> list[list[str]]:
    reader = PdfReader(io.BytesIO(content))
    if reader.is_encrypted:
        raise ScheduleImportError("PDF 已加密，请解除密码保护后再上传。")
    if len(reader.pages) > MAX_PDF_PAGES:
        raise ScheduleImportError(f"PDF 最多支持 {MAX_PDF_PAGES} 页，请仅保留课表页后再上传。")

    matrix = []
    has_text = False
    for page in reader.pages:
        text = page.extract_text(extraction_mode="layout")
        has_text = has_text or bool(text.strip())
        for line in text.splitlines():
            cells = re.split(r"\s{2,}|\t|\u3000|\s*\|\s*", line.strip())
            if len(cells) > 1:
                matrix.append(cells)
    if not has_text:
        raise ScheduleImportError("未读取到 PDF 文字。扫描件或图片版 PDF 请先转成可复制的表格，或使用 Excel 模板。")
    return matrix


def _read_matrix(file_name: str, content: bytes) -> list[list[str]]:
    suffix = file_name.lower().rsplit(".", 1)[-1] if "." in file_name else ""
    try:
        if suffix in {"csv", "txt"}:
            return _parse_csv(content)
        if suffix == "xlsx":
            return _parse_xlsx(content)
        if suffix == "xls":
            return _parse_xls(content)
        if suffix == "docx":
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                if archive.getinfo("word/document.xml").file_size > MAX_WORD_XML_BYTES:
                    raise ScheduleImportError("Word 表格过大，请仅保留课表内容后再上传。")
            return _parse_docx(content)
        if suffix == "pdf":
            return _read_pdf_timetable(content)
    except ScheduleImportError:
        raise
    except TranscriptParseError as exc:
        raise ScheduleImportError(str(exc)) from exc
    except Exception as exc:  # malformed document or spreadsheet
        raise ScheduleImportError("文件无法读取，请确认文件未损坏且格式与扩展名一致。") from exc
    if suffix == "doc":
        raise ScheduleImportError("请将旧版 Word 文件另存为 .docx 后再上传。")
    raise ScheduleImportError("暂不支持该文件格式，请上传 XLSX、XLS、CSV、DOCX 或 PDF。")


def _normalize_time(value: str) -> str | None:
    text = re.sub(r"\s|时|分", "", str(value).strip())
    match = re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?", text)
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def _split_time_range(value: str) -> tuple[str | None, str | None]:
    normalized = re.split(r"[-~～—–至到]", str(value).strip())
    if len(normalized) < 2:
        return None, None
    return _normalize_time(normalized[0]), _normalize_time(normalized[-1])


def _weekday(value: str) -> int | None:
    text = _clean(value)
    for prefix in ("星期", "周", "礼拜", "weekday", "day"):
        if text.startswith(prefix):
            text = text[len(prefix) :]
            break
    if text in WEEKDAY_TOKENS:
        return WEEKDAY_TOKENS[text]
    match = re.search(r"\d", text)
    if match and 1 <= int(match.group()) <= 7:
        return int(match.group())
    return None


def _normalize_date(value: str) -> str | None:
    text = (
        str(value).strip().replace("年", "-").replace("月", "-").replace("日", "")
        .replace("/", "-").replace(".", "-")
    )
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat()
    except ValueError:
        return None


def _week_range(value: str) -> tuple[int, int] | None:
    text = re.sub(r"[第周教学节\s]", "", str(value).strip())
    text = text.replace("～", "-").replace("~", "-").replace("—", "-").replace("至", "-")
    match = re.search(r"(\d{1,2})\s*-\s*(\d{1,2})", text)
    if match:
        return int(match.group(1)), int(match.group(2))
    match = re.fullmatch(r"(\d{1,2})", text)
    if match:
        return int(match.group(1)), int(match.group(1))
    return None


def _mode(value: str) -> str:
    text = _clean(value)
    if any(token in text for token in ("线上", "网课", "远程", "直播", "online")):
        return "online"
    return "offline"


def _semester_monday(value: str | None) -> date | None:
    if not value:
        return None
    parsed = _normalize_date(value)
    if parsed is None:
        raise ScheduleImportError("学期第一周日期格式必须为 YYYY-MM-DD。")
    return date.fromisoformat(parsed) - timedelta(days=date.fromisoformat(parsed).weekday())


def parse_schedule(
    file_name: str, content: bytes, semester_start: str | None = None,
    period_times: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Return an editable preview plus actionable issues for rejected rows."""
    suffix = file_name.lower().rsplit(".", 1)[-1] if "." in file_name else ""
    matrix = _read_matrix(file_name, content)
    warnings: list[str] = []
    try:
        headers, source_rows = _find_table(matrix)
    except ScheduleImportError:
        grid = read_weekday_grid(PdfReader(io.BytesIO(content))) if suffix == "pdf" else None
        if not grid:
            raise
        courses, rejected = grid
        if not courses:
            raise ScheduleImportError("识别到了星期网格，但无法读取课程和周次。")
        warnings.append(f"识别到 {len(courses)} 条有节次的课程安排（单双周和间断周次已展开）。未标节次的实践及其他课程需手动添加。")
        if rejected:
            warnings.append(f"另有 {rejected} 处课程信息未能识别，请对照原课表检查。")
        required = sorted({p for c in courses for p in (c.first_period, c.last_period)})
        if not period_times:
            return {
                "file_name": file_name, "file_type": suffix, "warnings": warnings,
                "required_periods": required,
            }
        times: dict[int, tuple[str, str]] = {}
        previous_end = ""
        for period in required:
            pair = period_times.get(str(period))
            if not isinstance(pair, list) or len(pair) != 2:
                raise ScheduleImportError(f"请填写第 {period} 节的开始和结束时间。")
            begin, end = (_normalize_time(item) for item in pair)
            if not begin or not end or not previous_end <= begin < end:
                raise ScheduleImportError(f"第 {period} 节时间无效或与上一节重叠，请核对本校作息。")
            times[period] = (begin, end)
            previous_end = end
        headers = ["课程名称", "星期", "开始时间", "结束时间", "教学周", "地点"]
        source_rows = [
            [c.topic, str(c.weekday), times[c.first_period][0], times[c.last_period][1],
             f"{c.first_week}-{c.last_week}周", c.location]
            for c in courses
        ]
    mapping = map_fields(headers)
    monday = _semester_monday(semester_start)

    issues: list[ScheduleImportIssue] = []
    rows: list[ScheduleImportRow] = []
    if mapping.get("topic") is None or mapping.get("weekday") is None:
        raise ScheduleImportError("缺少「课程名称」或「星期」列，请按模板整理后重试。")
    if mapping.get("week_start") is None and mapping.get("week_end") is None and mapping.get("week_range") is None:
        raise ScheduleImportError("缺少「教学周/周次」或「开始日期/结束日期」列，请按模板整理后重试。")
    if mapping.get("week_range") and monday is None:
        warnings.append("表格使用「周次」列，未填写学期第一周日期的行将被跳过。")

    def raw_value(row: list[str], field: str) -> str:
        header = mapping.get(field)
        if not header:
            return ""
        index = headers.index(header)
        return _cell(row[index]) if index < len(row) else ""

    for row_number, row in enumerate(source_rows, start=2):
        if suffix == "pdf" and row == headers:
            continue
        if len(rows) >= MAX_IMPORT_ROWS:
            warnings.append(f"单次最多导入 {MAX_IMPORT_ROWS} 节课，其余行已忽略。")
            break
        topic = raw_value(row, "topic").strip()
        weekday = _weekday(raw_value(row, "weekday"))
        start_time = _normalize_time(raw_value(row, "start_time"))
        end_time = _normalize_time(raw_value(row, "end_time"))
        if not start_time or not end_time:
            begin, finish = _split_time_range(raw_value(row, "time"))
            start_time = start_time or begin
            end_time = end_time or finish
        week_start = _normalize_date(raw_value(row, "week_start"))
        week_end = _normalize_date(raw_value(row, "week_end"))
        week_text = raw_value(row, "week_range")
        if (not week_start or not week_end) and week_text:
            if any(token in week_text for token in ("单", "双", "奇", "偶")):
                issues.append(ScheduleImportIssue(row=row_number, reason="暂不支持单双周，请改用起止日期", raw={}))
                continue
            span = _week_range(week_text)
            if monday is None:
                issues.append(ScheduleImportIssue(row=row_number, reason="使用周次时需填写学期第一周日期", raw={"周次": week_text}))
                continue
            if span is None or not (1 <= span[0] <= span[1] <= 30):
                issues.append(ScheduleImportIssue(row=row_number, reason=f"周次无法识别：{week_text}", raw={"周次": week_text}))
                continue
            week_start = (monday + timedelta(days=(span[0] - 1) * 7)).isoformat()
            week_end = (monday + timedelta(days=(span[1] - 1) * 7 + 6)).isoformat()
        if not topic or weekday is None or not start_time or not end_time or not week_start or not week_end:
            issues.append(ScheduleImportIssue(row=row_number, reason="课程名/星期/时间/教学周不完整或格式错误", raw={}))
            continue
        try:
            payload = PersonalSchedulePayload(
                topic=topic, weekday=weekday, start_time=start_time, end_time=end_time,
                week_start=week_start, week_end=week_end,
                location=raw_value(row, "location")[:160],
                mode=_mode(raw_value(row, "mode")),
                class_id=None, source_session_id=None, source_date=None, hidden=False,
            )
        except ValidationError as exc:
            reason = "；".join(error["msg"] for error in exc.errors()[:2])
            issues.append(ScheduleImportIssue(row=row_number, reason=reason, raw={}))
            continue
        rows.append(ScheduleImportRow(**payload.model_dump(), source_row=row_number))

    if not rows and not issues:
        raise ScheduleImportError("文件中没有可导入的课程行，请检查表头下方是否有数据。")
    if issues:
        warnings.append(f"{len(issues)} 行未能识别，已在下方列出，可修正文件后重新导入。")
    return {
        "file_name": file_name,
        "file_type": suffix,
        "headers": headers,
        "field_mapping": mapping,
        "rows": rows,
        "issues": issues,
        "warnings": warnings,
        "semester_start": monday.isoformat() if monday else None,
    }


def import_rows(manager, user_id: int, rows: list[PersonalSchedulePayload], mode: str = "append") -> ScheduleImportResult:
    """Persist previewed rows as independent personal courses in one transaction."""
    with SessionLocal() as db:
        manager._lock_write(db)
        try:
            rooms = {room.id for room in _rooms(db, user_id)}
            for row in rows:
                if row.class_id is not None and row.class_id not in rooms:
                    raise PermissionError("只能导入已加入课堂的课程")
                if row.source_session_id or row.hidden:
                    raise ValueError("导入仅支持独立个人课程，不支持隐藏或课堂调整")
            existing = db.query(PersonalSchedule).filter(
                PersonalSchedule.user_id == user_id,
                PersonalSchedule.class_id.is_(None),
                PersonalSchedule.source_session_id.is_(None),
            ).all()
            by_append = {(item.topic, item.weekday, item.start_time, item.week_start) for item in existing}
            by_replace = {(item.topic, item.weekday, item.week_start): item for item in existing}

            created: list[PersonalSchedule] = []
            seen: set[tuple[Any, ...]] = set()
            updated = skipped = 0
            for row in rows:
                values = row.model_dump()
                values.update({
                    "class_id": None, "source_session_id": None,
                    "source_date": None, "hidden": False,
                })
                append_key = (row.topic, row.weekday, row.start_time, row.week_start)
                replace_key = (row.topic, row.weekday, row.week_start)
                if mode == "append":
                    if append_key in by_append or append_key in seen:
                        skipped += 1
                        continue
                    item = PersonalSchedule(user_id=user_id, **values)
                    db.add(item)
                    created.append(item)
                    seen.add(append_key)
                    continue
                target = by_replace.get(replace_key)
                if target is not None:
                    for field in ("start_time", "end_time", "week_end", "location", "mode"):
                        setattr(target, field, values[field])
                    updated += 1
                elif replace_key in seen:
                    skipped += 1
                else:
                    item = PersonalSchedule(user_id=user_id, **values)
                    db.add(item)
                    created.append(item)
                    seen.add(replace_key)
            db.commit()
        except Exception:
            db.rollback()
            raise
        for item in created:
            db.refresh(item)
        return ScheduleImportResult(
            created=len(created), updated=updated, skipped=skipped,
            entries=[PersonalScheduleItem.model_validate(item) for item in created],
        )
