"""Personal timetable file import: parsing, idempotency, replace and boundaries."""

from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from common.db.session import SessionLocal
from common.models.learning import User
from common.security.auth import create_access_token
from services.teacher_service.app.main import app


@pytest.fixture
def importer():
    with SessionLocal() as db:
        users = [
            User(username=f"import-{uuid4().hex}", password_hash="disabled-test-login", role=role, is_active=True)
            for role in ("student", "student", "teacher")
        ]
        db.add_all(users)
        db.commit()
        tokens = [create_access_token(str(user.id)) for user in users]
    monday = date.today() - timedelta(days=date.today().weekday())
    with TestClient(app) as client:
        def request(who, method, path, *, data=None, files=None, params=None, status=200):
            options = {"headers": {"Authorization": f"Bearer {tokens[who]}"}}
            if files is not None:
                options["files"] = files
                options["params"] = params or {}
            else:
                options["json"] = data
            response = client.request(method, path, **options)
            assert response.status_code == status, response.text
            return response.json().get("data")

        yield request, monday


def timetable_csv(first="08:00-09:30", location="教三101"):
    return (
        "课程名称,星期,上课时间,教学周,地点,上课方式\n"
        f"高等数学,周一,{first},1-2周,{location},线下\n"
        "数据结构,周三,14:00~15:30,1-2周,教二202,线上\n"
    ).encode("utf-8")


def parse(request, monday, content=timetable_csv(), name="timetable.csv", who=0, status=200):
    return request(
        who, "POST", "/learning/schedule/me/import/parse",
        files={"file": (name, content, "application/octet-stream")},
        params={"semester_start": monday.isoformat()}, status=status,
    )


def test_csv_preview_import_and_idempotency(importer):
    request, monday = importer
    preview = parse(request, monday)
    assert preview["file_name"] == "timetable.csv"
    assert len(preview["rows"]) == 2
    assert preview["issues"] == []
    assert preview["rows"][0]["week_start"] == monday.isoformat()
    assert preview["rows"][0]["week_end"] == (monday + timedelta(days=13)).isoformat()
    assert preview["rows"][0]["start_time"] == "08:00"
    assert preview["rows"][1]["weekday"] == 3 and preview["rows"][1]["mode"] == "online"

    result = request(0, "POST", "/learning/schedule/me/import", data={"rows": preview["rows"], "mode": "append"})
    assert (result["created"], result["updated"], result["skipped"]) == (2, 0, 0)
    entries = request(0, "GET", f"/learning/schedule/me?week_start={monday}")["entries"]
    assert {e["topic"] for e in entries if e["source"] == "personal"} == {"高等数学", "数据结构"}
    assert any(e["topic"] == "高等数学" and e["start_time"] == "08:00" and e["location"] == "教三101" for e in entries)

    repeat = request(0, "POST", "/learning/schedule/me/import", data={"rows": preview["rows"], "mode": "append"})
    assert (repeat["created"], repeat["skipped"]) == (0, 2)
    assert len(request(0, "GET", f"/learning/schedule/me?week_start={monday}")["personal"]) == 2
    assert request(1, "GET", "/learning/schedule/me")["personal"] == []


def test_replace_updates_same_course_and_keeps_others(importer):
    request, monday = importer
    first = request(
        0, "POST", "/learning/schedule/me/import",
        data={"rows": parse(request, monday)["rows"], "mode": "append"},
    )
    request(
        0, "POST", "/learning/schedule/me/personal",
        data={"topic": "独立自习", "weekday": 5, "start_time": "19:00", "end_time": "20:00",
              "week_start": monday.isoformat(), "week_end": (monday + timedelta(days=13)).isoformat(),
              "class_id": None, "source_session_id": None, "source_date": None, "hidden": False},
    )
    changed = parse(request, monday, timetable_csv(first="10:00-11:30", location="教五305"))
    result = request(0, "POST", "/learning/schedule/me/import", data={"rows": changed["rows"], "mode": "replace"})
    assert (result["created"], result["updated"], result["skipped"]) == (0, 2, 0)
    personal = request(0, "GET", f"/learning/schedule/me?week_start={monday}")["personal"]
    assert len(personal) == 3
    maths = next(item for item in personal if item["topic"] == "高等数学")
    assert (maths["start_time"], maths["location"]) == ("10:00", "教五305")
    assert maths["id"] == first["entries"][0]["id"]
    assert any(item["topic"] == "独立自习" for item in personal)


def test_xlsx_parse_and_invalid_rows_are_reported(importer):
    import io

    from openpyxl import Workbook

    request, monday = importer
    book = Workbook()
    sheet = book.active
    sheet.append(["课程名称", "星期", "开始时间", "结束时间", "开始日期", "结束日期", "教室"])
    sheet.append(["操作系统", "星期二", "08:00", "09:40", monday.isoformat(), (monday + timedelta(days=6)).isoformat(), "教一101"])
    sheet.append(["异常课程", "周六", "25:99", "26:00", monday.isoformat(), (monday + timedelta(days=6)).isoformat(), ""])
    buffer = io.BytesIO()
    book.save(buffer)
    preview = parse(request, monday, buffer.getvalue(), name="课表.xlsx")
    assert preview["file_type"] == "xlsx"
    assert len(preview["rows"]) == 1
    assert preview["rows"][0]["topic"] == "操作系统"
    assert len(preview["issues"]) == 1 and preview["issues"][0]["row"] == 3
    assert any("行未能识别" in warning for warning in preview["warnings"])


def test_import_boundaries(importer):
    request, monday = importer
    rows = parse(request, monday)["rows"]
    assert request(2, "POST", "/learning/schedule/me/import", data={"rows": rows}, status=403) is None
    assert parse(request, monday, who=2, status=403) is None
    assert request(0, "POST", "/learning/schedule/me/import", data={"rows": [{**rows[0], "class_id": 987654}], "mode": "append"}, status=403) is None
    assert request(0, "POST", "/learning/schedule/me/import", data={"rows": [], "mode": "append"}, status=422) is None
    preview = parse(request, monday, b"not, a, timetable\n1,2,3\n", name="bad.csv", status=422)
    assert preview is None


def test_pasted_timetable_text_can_be_parsed(importer):
    request, monday = importer
    text = "课程名称\t星期\t上课时间\t教学周\t地点\n操作系统\t星期二\t08:00-09:40\t1-2周\t教一101"
    preview = request(
        0, "POST", "/learning/schedule/me/import/parse",
        files={"text": (None, text)},
        params={"semester_start": monday.isoformat()},
    )
    assert preview["file_name"] == "pasted.txt"
    assert len(preview["rows"]) == 1 and preview["rows"][0]["topic"] == "操作系统"


def test_academic_profile_edit_budget(importer):
    request, _ = importer
    url = "/learning/profile/academic"
    profile = request(0, "GET", url)
    assert profile["edit_count"] == 0 and profile["remaining_edits"] == 3

    saved = request(0, "PUT", url, data={"school": "广西科技大学", "department": "软件学院", "enrollment_year": 2024})
    assert saved["remaining_edits"] == 2 and saved["school"] == "广西科技大学"
    assert request(0, "PUT", url, data={"school": "广西科技大学", "department": "软件学院", "enrollment_year": 2024})["edit_count"] == 1
    request(0, "PUT", url, data={"school": "A 大学", "department": "软件学院", "enrollment_year": 2024})
    request(0, "PUT", url, data={"school": "B 大学", "department": "软件学院", "enrollment_year": 2024})
    request(0, "PUT", url, data={"school": "C 大学", "department": "软件学院", "enrollment_year": 2024}, status=409)
    assert request(0, "GET", url)["remaining_edits"] == 0
    assert request(2, "GET", url, status=403) is None
