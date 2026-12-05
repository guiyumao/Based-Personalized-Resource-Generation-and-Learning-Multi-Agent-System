"""Direct academic-system (教务系统) binding, encryption and timetable sync."""

from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from common.db.session import SessionLocal
from common.models.jw_account import JwAccount
from common.models.learning import User
from common.models.student_academic import StudentAcademicProfile
from common.security.auth import create_access_token
from services.teacher_service.app.main import app
from services.teacher_service.app.services import jw_crypto


@pytest.fixture
def jw_client():
    with SessionLocal() as db:
        users = [
            User(username=f"jw-{uuid4().hex}", password_hash="disabled-test-login", role=role, is_active=True)
            for role in ("student", "student", "teacher")
        ]
        db.add_all(users)
        db.commit()
        tokens = [create_access_token(str(user.id)) for user in users]
        ids = [user.id for user in users]
    monday = date.today() - timedelta(days=date.today().weekday())
    with TestClient(app) as client:
        def request(who, method, path, *, data=None, status=200):
            response = client.request(
                method, path,
                headers={"Authorization": f"Bearer {tokens[who]}"},
                json=data,
            )
            assert response.status_code == status, response.text
            return response.json().get("data") if status < 400 else response.json()

        yield request, monday, ids, tokens


def test_encryption_roundtrip_and_mask():
    token = jw_crypto.encrypt("2024001234")
    assert token != "2024001234"
    assert jw_crypto.decrypt(token) == "2024001234"
    assert jw_crypto.mask("2024001234") == "2024**1234"
    with pytest.raises(ValueError):
        jw_crypto.decrypt("tampered-token")


def test_provider_list(jw_client):
    request, _, _, _ = jw_client
    providers = request(0, "GET", "/learning/jw/providers")
    codes = {p["code"] for p in providers}
    assert {"demo", "zhengfang"} <= codes
    demo = next(p for p in providers if p["code"] == "demo")
    assert demo["enabled"] is True and demo["needs_captcha"] is False


def test_bind_sync_commit_and_unbind(jw_client):
    request, monday, ids, _ = jw_client

    # Credentials are verified before anything is stored.
    request(0, "POST", "/learning/jw/account", data={"provider": "demo", "account": "2024001234", "password": "x"}, status=422)
    with SessionLocal() as db:
        assert db.get(JwAccount, (ids[0], "demo")) is None

    bound = request(0, "POST", "/learning/jw/account", data={
        "provider": "demo", "account": "2024001234", "password": "pass1234",
    })
    assert bound["account_masked"] == "2024**1234" and bound["status"] == "active"

    # Password never leaves the API and is encrypted at rest.
    assert "password" not in bound and "secret" not in str(bound).lower()
    with SessionLocal() as db:
        row = db.get(JwAccount, (ids[0], "demo"))
        assert row.account_enc != "2024001234"
        assert row.secret_enc != "pass1234"
        assert jw_crypto.decrypt(row.secret_enc) == "pass1234"

    # Sync returns an editable preview (nothing written yet).
    preview = request(0, "POST", "/learning/jw/sync", data={
        "provider": "demo", "semester_start": monday.isoformat(),
    })
    assert len(preview["rows"]) == 6 and preview["file_type"] == "jw"
    assert request(0, "GET", f"/learning/schedule/me?week_start={monday}")["personal"] == []

    # Reuse the existing file-import commit endpoint.
    rows = preview["rows"]
    result = request(0, "POST", "/learning/schedule/me/import", data={"rows": rows, "mode": "replace"})
    assert result["created"] == 6
    personal = request(0, "GET", f"/learning/schedule/me?week_start={monday}")["personal"]
    assert len(personal) == 6
    assert {item["topic"] for item in personal} == {r["topic"] for r in rows}

    # A second sync + commit is idempotent under replace.
    again = request(0, "POST", "/learning/jw/sync", data={
        "provider": "demo", "semester_start": monday.isoformat(),
    })
    repeated = request(0, "POST", "/learning/schedule/me/import", data={"rows": again["rows"], "mode": "replace"})
    assert repeated["created"] == 0 and repeated["updated"] == 6

    # sync_count advanced; unbind clears the stored credential.
    account = request(0, "GET", "/learning/jw/accounts")[0]
    assert account["sync_count"] == 2 and account["last_sync_at"]
    request(0, "DELETE", "/learning/jw/account/demo")
    assert request(0, "GET", "/learning/jw/accounts") == []
    request(0, "POST", "/learning/jw/sync", data={
        "provider": "demo", "semester_start": monday.isoformat(),
    }, status=422)


def test_school_portal_from_academic_profile(jw_client):
    request, _, ids, _ = jw_client

    # Without a profile school the endpoint offers no portal and asks for a school.
    empty = request(0, "GET", "/learning/jw/school-portal")
    assert empty["matched"] is False and empty["portal"] is None

    with SessionLocal() as db:
        db.add(StudentAcademicProfile(user_id=ids[0], school="广西科技大学", department="", enrollment_year=None))
        db.commit()

    resolved = request(0, "GET", "/learning/jw/school-portal")
    assert resolved["school"] == "广西科技大学"
    assert resolved["matched"] is True
    assert resolved["portal"]["url"] == "https://jwxt.gxust.edu.cn/xtgl/login_slogin.html"
    assert resolved["portal"]["matched_by"] == "catalog"

    # The profile page can resolve the school currently selected in the form,
    # before it has been saved: an alias must still match.
    preview = request(0, "GET", "/learning/jw/school-portal?school=%E5%B9%BF%E8%A5%BF%E7%A7%91%E5%A4%A7")
    assert preview["school"] == "广西科技大学"
    assert preview["matched"] is True
    assert preview["portal"]["url"] == "https://jwxt.gxust.edu.cn/xtgl/login_slogin.html"

    # Student-typed URLs are ignored: they must never become jump targets.
    custom = request(0, "GET", "/learning/jw/school-portal?custom_url=jwxt.example.edu.cn")
    assert "jwxt.example.edu.cn" not in str(custom["portal"])
    assert "不接受手动填写" in custom["hint"]

    # Teacher role is not allowed to use student-facing endpoints.
    request(2, "GET", "/learning/jw/school-portal", status=403)


def test_boundaries_and_isolation(jw_client):
    request, monday, ids, _ = jw_client
    request(0, "POST", "/learning/jw/account", data={"provider": "demo", "account": "2024000001", "password": "pass1234"})

    # A second student does not see or use the first student's binding.
    assert request(1, "GET", "/learning/jw/accounts") == []
    request(1, "POST", "/learning/jw/sync", data={
        "provider": "demo", "semester_start": monday.isoformat(),
    }, status=422)

    # Unsupported provider and teacher role are rejected.
    request(0, "POST", "/learning/jw/account", data={"provider": "unknown", "account": "1", "password": "pass1234"}, status=422)
    request(2, "GET", "/learning/jw/accounts", status=403)
    request(2, "GET", "/learning/jw/providers", status=403)


def test_zhengfang_html_parser():
    from services.teacher_service.app.services.jw_providers.zhengfang import (
        parse_periods,
        parse_timetable_html,
        parse_weeks,
    )

    assert parse_periods("1-2节") == ("08:00", "09:40")
    assert parse_weeks("1-16周", date(2026, 9, 7)) == ("2026-09-07", "2026-12-27")
    html = """<table><tr><th>节次</th><th>星期一</th><th>星期二</th><th>星期三</th></tr>
    <tr><td>1-2节</td><td>高等数学\n张三\n1-16周\n教三101</td><td></td>
    <td>数据结构\n李四\n1-16周\n信息楼305</td></tr>
    <tr><td>3-4节</td><td></td><td>大学英语\n王五\n3-8周\n外语楼110</td><td></td></tr></table>"""
    result = parse_timetable_html(html, date(2026, 9, 7))
    assert len(result.lessons) == 3
    by_topic = {item.topic: item for item in result.lessons}
    assert by_topic["高等数学"].weekday == 1 and by_topic["高等数学"].location == "教三101"
    assert by_topic["数据结构"].weekday == 3
    assert by_topic["大学英语"].weekday == 2 and by_topic["大学英语"].week_start == "2026-09-21"


def test_upstream_credential_rejection_is_not_a_platform_401(jw_client):
    """A rejected academic-system password must not look like an expired session.

    The SPA signs the learner out on any 401 from a business endpoint, which
    would turn a typo in the 教务 password into a full session loss.
    """

    request, monday, _, _ = jw_client
    request(0, "POST", "/learning/jw/account", data={
        "provider": "demo", "account": "2024001234", "password": "x",
    }, status=422)
    request(0, "POST", "/learning/jw/sync", data={
        "provider": "demo", "semester_start": monday.isoformat(),
    }, status=422)
