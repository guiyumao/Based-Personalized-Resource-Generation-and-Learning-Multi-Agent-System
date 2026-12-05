"""School catalog -> academic-system (教务系统) portal resolution.

The contract these tests protect: a school maps to *its own* system entry, the
address is always read from the backend catalog, and no student-typed URL can
ever become a jump target.
"""

import pytest

from common.db.session import SessionLocal
from common.models.jw_school import JwSchool, STATUS_ACTIVE, STATUS_PENDING
from services.teacher_service.app.services import jw_catalog, jw_portal_probe, jw_portals


@pytest.fixture(scope="module")
def catalog():
    with SessionLocal() as db:
        jw_catalog.seed(db)
    yield
    with SessionLocal() as db:
        db.query(JwSchool).filter(JwSchool.code.like("custom-%")).delete(synchronize_session=False)
        db.commit()


def test_verified_school_resolves_to_its_own_system(catalog):
    result = jw_portals.resolve_school_portal("广西科技大学")
    assert result.matched is True
    assert result.status == STATUS_ACTIVE
    assert result.portal is not None
    assert result.portal.url == "https://jwxt.gxust.edu.cn/xtgl/login_slogin.html"
    assert "正方" in result.portal.system_name
    assert result.portal.sync_supported is True


def test_alias_and_normalization_match(catalog):
    for name in ("广西科大", "gxust", " 广西 科技大学 ", "广西科技大学(柳州)"):
        result = jw_portals.resolve_school_portal(name)
        assert result.matched is True, f"{name!r} should match"
        assert result.portal is not None
        assert result.portal.url.startswith("https://jwxt.gxust.edu.cn/")


def test_unknown_and_empty_school_do_not_match(catalog):
    for name in ("某某不存在大学", "", "???"):
        result = jw_portals.resolve_school_portal(name)
        assert result.matched is False
        assert result.portal is None
        assert result.status == "unknown"
    assert jw_portals.resolve_school_portal("").hint
    assert jw_portals.resolve_school_portal("某某不存在大学").can_request is True


def test_student_typed_url_cannot_become_a_portal(catalog):
    result = jw_portals.resolve_school_portal("测试大学", "jwxt.example.edu.cn")
    assert result.matched is False
    assert result.portal is None
    assert "jwxt.example.edu.cn" not in result.model_dump_json()
    assert "不接受手动填写" in result.hint


@pytest.mark.parametrize(
    "bad",
    [
        "javascript:alert(1)", "data:text/html,x", "file:///etc/passwd",
        "https://", "", "   ", "ftp://jw.example.edu.cn", "https://a_b.example.com",
    ],
)
def test_unsafe_custom_urls_are_never_returned(catalog, bad):
    result = jw_portals.resolve_school_portal("", bad)
    assert result.matched is False
    assert result.portal is None


def test_pending_school_reports_onboarding_instead_of_asking_for_a_url(catalog):
    with SessionLocal() as db:
        row = JwSchool(code="custom-test-pending", name="测试收录中大学", status=STATUS_PENDING)
        db.add(row)
        db.commit()
    result = jw_portals.resolve_school_portal("测试收录中大学")
    assert result.matched is True
    assert result.status == STATUS_PENDING
    assert result.portal is None
    assert result.can_request is True
    assert "收录中" in result.hint


def test_admin_can_onboard_school_with_a_verified_portal(catalog):
    with SessionLocal() as db:
        row = JwSchool(code="custom-test-active", name="测试已收录大学", status=STATUS_PENDING)
        db.add(row)
        db.commit()
        jw_catalog.save(
            db, "custom-test-active",
            base_url="https://jwxt.example.edu.cn",
            login_path="/xtgl/login_slogin.html",
            system_code="zhengfang_xtgl",
            status=STATUS_ACTIVE,
            note="管理员已核验",
            actor_id=None,
        )
    result = jw_portals.resolve_school_portal(school_code="custom-test-active")
    assert result.matched is True
    assert result.portal is not None
    assert result.portal.url == "https://jwxt.example.edu.cn/xtgl/login_slogin.html"
    assert result.portal.matched_by == "admin"
    assert "正方" in result.portal.system_name


def test_official_sites_are_not_academic_systems():
    official = (
        '<html><head><title>广西科技大学教务处</title></head>'
        '<body><a href="/news">学校新闻</a><a href="/jwxt">教务系统入口</a></body></html>'
    )
    code, ok, reason = jw_portal_probe.classify(official, "https://jwc.gxust.edu.cn/")
    assert ok is False and code == ""
    assert "官网" in reason or "教务处" in reason

    login = (
        '<html><head><title>教学管理信息服务平台</title></head>'
        '<body><form><input name="yhm"><input name="mm" type="password">'
        '<input id="csrftoken" type="hidden"></form>正方教务</body></html>'
    )
    code, ok, _ = jw_portal_probe.classify(login, "https://jwxt.gxust.edu.cn/xtgl/login_slogin.html")
    assert ok is True and code == "zhengfang_xtgl"
