"""正方新版 xtgl 门户的登录契约：csrftoken 回放 + RSA 加密密码。

门户地址与登录页结构取自真实院校门户（http://jwxt.gxust.edu.cn 重定向到
/xtgl/login_slogin.html），因此夹具就是线上页面本身。这里不联网，只验证
适配器把真门户要求的字段原样回放、密码按公钥加密、失败时带回门户提示。
"""

import base64
import pathlib

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from services.teacher_service.app.services.jw_providers.base import JwAuthError, JwFetchError
from services.teacher_service.app.services.jw_providers.zhengfang import (
    ZhengfangJwProvider,
    rsa_encrypt_password,
)

FIXTURE = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "jw" / "xtgl_login.html"


def _login_page() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def _keypair() -> tuple[rsa.RSAPrivateKey, dict[str, str]]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
    numbers = key.public_key().public_numbers()
    material = {
        "modulus": base64.b64encode(numbers.n.to_bytes(128, "big")).decode("ascii"),
        "exponent": base64.b64encode(numbers.e.to_bytes(3, "big")).decode("ascii"),
    }
    return key, material


class FakeResponse:
    def __init__(self, text: str = "", url: str = "", status_code: int = 200, payload: dict | None = None):
        self.text = text
        self.url = httpx.URL(url) if url else httpx.URL("https://jw.example.edu.cn/")
        self.status_code = status_code
        self._payload = payload or {}
        self.encoding = "utf-8"
        self.apparent_encoding = "utf-8"

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("request failed", request=None, response=None)

    def json(self) -> dict:
        return self._payload


class FakeClient:
    """Stands in for httpx.Client: routes by path, records the login POST."""

    def __init__(self, routes: dict[str, FakeResponse]):
        self.routes = routes
        self.posts: list[tuple[str, dict]] = []
        self.base_url = "https://jw.example.edu.cn"
        self.closed = False

    def get(self, path: str, params: dict | None = None) -> FakeResponse:
        if path not in self.routes:
            raise AssertionError(f"unexpected GET {path} params={params}")
        return self.routes[path]

    def post(self, path: str, data: dict | None = None) -> FakeResponse:
        self.posts.append((path, dict(data or {})))
        return self.routes["post"]

    def close(self) -> None:
        self.closed = True


def _provider(monkeypatch, *, flavor: str = "xtgl", captcha: str = "auto") -> ZhengfangJwProvider:
    monkeypatch.setenv("JW_ZHENGFANG_BASE_URL", "https://jw.example.edu.cn")
    monkeypatch.setenv("JW_ZHENGFANG_FLAVOR", flavor)
    monkeypatch.setenv("JW_ZHENGFANG_CAPTCHA", captcha)
    return ZhengfangJwProvider()


def test_xtgl_login_replays_csrf_and_encrypts_password(monkeypatch):
    provider = _provider(monkeypatch)
    key, material = _keypair()
    success = FakeResponse(text="<html><body>教学管理信息服务平台</body></html>",
                           url="https://jw.example.edu.cn/xtgl/index_initMenu.html")
    client = FakeClient({
        provider.login_path: FakeResponse(text=_login_page(), url="https://jw.example.edu.cn/xtgl/login_slogin.html"),
        "/xtgl/login_getPublicKey.html": FakeResponse(payload=material),
        "post": success,
    })
    monkeypatch.setattr(provider, "_client", lambda: client)

    provider.verify("2024001234", "s3cret-pass")

    path, payload = client.posts[-1]
    assert path == "/xtgl/login_slogin.html"
    assert payload["yhm"] == "2024001234"
    # 门户登录页的隐藏位必须原样回放，否则新会话拿不到学校上下文。
    assert payload["csrftoken"]
    assert payload["language"] == "zh_CN"
    # 门户把学校代码等标志放在表单之外，浏览器不会提交；这里也不能凭空塞进去。
    assert "xxdm" not in payload
    assert "s3cret-pass" not in str(payload.values())
    plain = key.decrypt(base64.b64decode(payload["mm"]), padding.PKCS1v15()).decode("utf-8")
    assert plain == "s3cret-pass"


def test_xtgl_login_surfaces_portal_message(monkeypatch):
    provider = _provider(monkeypatch)
    _, material = _keypair()
    rejected = FakeResponse(
        text='<html><div id="tips">用户名或密码不正确</div><input id="csrftoken" value="abc"/></html>',
        url="https://jw.example.edu.cn/xtgl/login_slogin.html",
    )
    client = FakeClient({
        provider.login_path: FakeResponse(text=_login_page()),
        "/xtgl/login_getPublicKey.html": FakeResponse(payload=material),
        "post": rejected,
    })
    monkeypatch.setattr(provider, "_client", lambda: client)

    with pytest.raises(JwAuthError) as excinfo:
        provider.verify("2024001234", "wrong")
    assert "用户名或密码不正确" in str(excinfo.value)


def test_xtgl_captcha_required_by_portal(monkeypatch):
    provider = _provider(monkeypatch)
    page = _login_page().replace('id="dlsfbxyzm" value= 0', 'id="dlsfbxyzm" value= 1')
    assert 'id="dlsfbxyzm" value= 1' in page
    client = FakeClient({provider.login_path: FakeResponse(text=page), "post": FakeResponse(text="")})
    monkeypatch.setattr(provider, "_client", lambda: client)

    with pytest.raises(JwAuthError) as excinfo:
        provider.verify("2024001234", "s3cret-pass")
    assert "验证码" in str(excinfo.value)
    assert not client.posts, "must not submit a login without the required captcha"


def test_xtgl_plain_password_when_portal_disables_encryption(monkeypatch):
    provider = _provider(monkeypatch)
    page = _login_page().replace('id="mmsfjm" value= 1', 'id="mmsfjm" value= 0')
    client = FakeClient({
        provider.login_path: FakeResponse(text=page),
        "post": FakeResponse(text="<html>ok</html>", url="https://jw.example.edu.cn/xtgl/index_initMenu.html"),
    })
    monkeypatch.setattr(provider, "_client", lambda: client)

    provider.verify("2024001234", "s3cret-pass")
    assert client.posts[-1][1]["mm"] == "s3cret-pass"


def test_legacy_portal_still_posts_txt_fields(monkeypatch):
    provider = _provider(monkeypatch, flavor="auto", captcha="false")
    legacy_page = (
        '<html><form action="/login.aspx" method="post">'
        '<input type="hidden" name="__VIEWSTATE" value="VS" />'
        '<input type="text" name="txtUserName" value="" />'
        '<input type="password" name="txtPassword" value="" />'
        "</form></html>"
    )
    client = FakeClient({
        provider.login_path: FakeResponse(text=legacy_page),
        "post": FakeResponse(text="<html><body>学生个人课表</body></html>"),
    })
    monkeypatch.setattr(provider, "_client", lambda: client)

    provider.verify("2024001234", "s3cret-pass")
    path, payload = client.posts[-1]
    assert path == "/login.aspx"
    assert payload["txtUserName"] == "2024001234"
    assert payload["__VIEWSTATE"] == "VS"


def test_flavor_defaults_to_no_captcha_for_xtgl(monkeypatch):
    xtgl = _provider(monkeypatch, flavor="xtgl", captcha="auto")
    assert xtgl.needs_captcha is False
    legacy = _provider(monkeypatch, flavor="auto", captcha="auto")
    assert legacy.needs_captcha is True


def test_timetable_redirected_to_login_is_reported_clearly(monkeypatch):
    provider = _provider(monkeypatch)
    _, material = _keypair()
    client = FakeClient({
        provider.login_path: FakeResponse(text=_login_page()),
        "/xtgl/login_getPublicKey.html": FakeResponse(payload=material),
        "post": FakeResponse(text="<html>ok</html>", url="https://jw.example.edu.cn/xtgl/index_initMenu.html"),
    })
    monkeypatch.setattr(provider, "_client", lambda: client)
    timetable = FakeResponse(text=_login_page(), url="https://jw.example.edu.cn/xtgl/login_slogin.html")
    client.routes[provider.timetable_path] = timetable

    with pytest.raises(JwFetchError) as excinfo:
        provider.fetch("2024001234", "s3cret-pass", "2026-09-07")
    assert "登录页" in str(excinfo.value)


def test_rsa_helper_rejects_oversized_password():
    _, material = _keypair()
    with pytest.raises(JwAuthError):
        rsa_encrypt_password(material["modulus"], material["exponent"], "x" * 200)
