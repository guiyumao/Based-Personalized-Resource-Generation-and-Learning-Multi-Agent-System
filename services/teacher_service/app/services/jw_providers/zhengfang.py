"""Adapter for 正方教务管理系统 (Zhengfang) Web endpoints.

正方 deployments differ in host, in the exact control IDs, and in whether they run
the legacy ASP.NET portal (`/login.aspx` + `txtUserName`) or the newer `xtgl` portal
(`/xtgl/login_slogin.html` + `csrftoken`, password encrypted with the portal's RSA
key). The adapter is driven by environment configuration and detects the flavour
from the login page when not set explicitly. Nothing is written to the database here.

Configuration (environment):
    JW_ZHENGFANG_BASE_URL     e.g. https://jw.example.edu.cn
    JW_ZHENGFANG_FLAVOR       auto (default) | legacy | xtgl
    JW_ZHENGFANG_LOGIN_PATH   default /login.aspx (legacy) or /xtgl/login_slogin.html (xtgl)
    JW_ZHENGFANG_TIMETABLE_PATH default /xskbcx.aspx
    JW_ZHENGFANG_TIMETABLE_GNMKDM optional menu id appended to the timetable request
    JW_ZHENGFANG_CAPTCHA       auto (default: on for legacy, off for xtgl) | true | false
    JW_ZHENGFANG_CAPTCHA_PATH default /CheckCode.aspx (legacy) or /kaptcha (xtgl)
"""

from __future__ import annotations

import base64
import os
import re
import threading
import time
import uuid
from datetime import date, timedelta

import httpx
from bs4 import BeautifulSoup

from services.teacher_service.app.schemas.jw import JwTimetableLesson
from services.teacher_service.app.services.jw_providers.base import (
    JwAuthError,
    JwConfigError,
    JwFetchError,
    JwFetchResult,
    JwProvider,
)

# Default 正方 period -> clock time table (first and last period of each slot).
DEFAULT_PERIODS: dict[int, tuple[str, str]] = {
    1: ("08:00", "08:45"), 2: ("08:55", "09:40"),
    3: ("10:00", "10:45"), 4: ("10:55", "11:40"),
    5: ("14:00", "14:45"), 6: ("14:55", "15:40"),
    7: ("16:00", "16:45"), 8: ("16:55", "17:40"),
    9: ("19:00", "19:45"), 10: ("19:55", "20:40"),
    11: ("20:50", "21:35"), 12: ("21:45", "22:30"),
}

_SESSION_TTL_SECONDS = 600
_SESSION_LOCK = threading.Lock()
_SESSIONS: dict[str, tuple[float, httpx.Client]] = {}


def _remember(client: httpx.Client) -> str:
    token = uuid.uuid4().hex
    with _SESSION_LOCK:
        now = time.time()
        for key, (created, _) in list(_SESSIONS.items()):
            if now - created > _SESSION_TTL_SECONDS:
                _SESSIONS.pop(key, None)
        _SESSIONS[token] = (now, client)
    return token


def _restore(token: str | None) -> httpx.Client | None:
    if not token:
        return None
    with _SESSION_LOCK:
        entry = _SESSIONS.get(token)
        if not entry:
            return None
        created, client = entry
        if time.time() - created > _SESSION_TTL_SECONDS:
            _SESSIONS.pop(token, None)
            return None
        return client


def _hidden_fields(html: str) -> dict[str, str]:
    soup = BeautifulSoup(html, "html.parser")
    fields: dict[str, str] = {}
    for tag in soup.find_all("input"):
        if str(tag.get("type", "")).lower() != "hidden":
            continue
        name = tag.get("name")
        if name:
            fields[name] = str(tag.get("value", ""))
    return fields


def _login_form(html: str) -> tuple[str, dict[str, str]] | None:
    """Return (action, fields) for the portal login form.

    The `xtgl` portal posts the whole hidden block back (school code, language,
    password-encryption flags), so the form has to be replayed verbatim.
    """

    soup = BeautifulSoup(html, "html.parser")
    for form in soup.find_all("form"):
        names = {tag.get("name") for tag in form.find_all("input") if tag.get("name")}
        if not ({"yhm", "mm"} <= names or {"txtUserName", "txtPassword"} <= names):
            continue
        fields: dict[str, str] = {}
        for tag in form.find_all("input"):
            name = tag.get("name")
            if not name:
                continue
            input_type = str(tag.get("type", "text")).lower()
            # Replay hidden values plus empty defaults; never echo a typed password.
            fields[name] = str(tag.get("value", "")) if input_type == "hidden" else ""
        return str(form.get("action") or ""), fields
    return None


def rsa_encrypt_password(modulus_b64: str, exponent_b64: str, password: str) -> str:
    """Encrypt a password the way 正方's login.js does.

    login.js runs `hex2b64(rsaKey.encrypt(password))`, i.e. base64 of a raw
    RSAES-PKCS1-v1_5 ciphertext built from the base64 modulus/exponent.
    """

    modulus = int.from_bytes(base64.b64decode(modulus_b64), "big")
    exponent = int.from_bytes(base64.b64decode(exponent_b64), "big")
    message = password.encode("utf-8")
    key_size = (modulus.bit_length() + 7) // 8
    padding_length = key_size - len(message) - 3
    if padding_length < 8:
        raise JwAuthError("密码超出教务系统公钥可加密长度，请联系管理员。")
    padding = bytearray()
    while len(padding) < padding_length:
        byte = os.urandom(1)[0]
        if byte:
            padding.append(byte)
    block = b"\x00\x02" + bytes(padding) + b"\x00" + message
    cipher = pow(int.from_bytes(block, "big"), exponent, modulus).to_bytes(key_size, "big")
    return base64.b64encode(cipher).decode("ascii")


def _login_message(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    tips = soup.find(id="tips") or soup.find(class_="alert-danger")
    if tips:
        text = tips.get_text(" ", strip=True)
        if text:
            return text[:160]
    return ""


def parse_periods(value: str) -> tuple[str, str] | None:
    """Parse 正方 period notation such as '1-2节' / '3-4' / '第5-6节'."""

    match = re.search(r"(\d{1,2})\s*[-~至到]\s*(\d{1,2})", str(value or ""))
    if not match:
        single = re.search(r"第?\s*(\d{1,2})\s*节", str(value or ""))
        if single:
            number = int(single.group(1))
            slot = DEFAULT_PERIODS.get(number)
            return slot if slot else None
        return None
    first, last = int(match.group(1)), int(match.group(2))
    begin = DEFAULT_PERIODS.get(first)
    finish = DEFAULT_PERIODS.get(last)
    if begin and finish:
        return begin[0], finish[1]
    return None


def parse_weeks(value: str, semester_start: date) -> tuple[str, str] | None:
    """Map '1-16周' to concrete dates relative to the semester's first Monday."""

    match = re.search(r"(\d{1,2})\s*[-~至到]\s*(\d{1,2})", str(value or ""))
    if not match:
        single = re.search(r"第?\s*(\d{1,2})\s*周", str(value or ""))
        if single:
            first = last = int(single.group(1))
        else:
            return None
    else:
        first, last = int(match.group(1)), int(match.group(2))
    if not (1 <= first <= last <= 30):
        return None
    start = semester_start + timedelta(weeks=first - 1)
    end = semester_start + timedelta(weeks=last - 1, days=6)
    return start.isoformat(), end.isoformat()


def parse_timetable_html(html: str, semester_start: date, term_label: str = "") -> JwFetchResult:
    """Parse a 正方 student timetable HTML table into structured lessons."""

    soup = BeautifulSoup(html, "html.parser")
    lessons: list[JwTimetableLesson] = []
    warnings: list[str] = []

    weekday_headers: list[int | None] = []
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if len(rows) < 2:
            continue
        header_cells = rows[0].find_all(["th", "td"])
        header_days = []
        for cell in header_cells:
            text = cell.get_text(" ", strip=True)
            for token in ("一", "二", "三", "四", "五", "六", "日", "天"):
                if f"周{token}" in text or f"星期{token}" in text:
                    header_days.append({"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "日": 7, "天": 7}[token])
                    break
            else:
                header_days.append(None)
        if sum(1 for day in header_days if day) < 3:
            continue

        for row in rows[1:]:
            cells = row.find_all(["td", "th"])
            period_text = cells[0].get_text(" ", strip=True) if cells else ""
            period_slot = parse_periods(period_text)
            # cells[0] is the period column, so cells[1:] aligns with header_days[1:].
            for column_index, cell in enumerate(cells[1:], start=1):
                if column_index >= len(header_days) or not header_days[column_index]:
                    continue
                raw = cell.get_text("\n", strip=True)
                if not raw or len(raw) < 4:
                    continue
                lines = [part.strip() for part in raw.splitlines() if part.strip()]
                if not lines:
                    continue
                topic = lines[0]
                joined = " ".join(lines)
                if any(token in topic for token in ("节", "周", "星期")):
                    topic = topic[:40]
                slot = period_slot or parse_periods(joined)
                weeks = parse_weeks(joined, semester_start)
                if not slot or not weeks:
                    warnings.append(f"无法解析课程「{topic}」的时间或周次，已跳过。")
                    continue
                room = ""
                for line in lines[1:]:
                    if "楼" in line or "教" in line or "室" in line or re.search(r"[A-Z]?\d{3,4}", line):
                        room = line[:160]
                        break
                lessons.append(
                    JwTimetableLesson(
                        topic=topic[:160],
                        weekday=header_days[column_index],
                        start_time=slot[0],
                        end_time=slot[1],
                        week_start=weeks[0],
                        week_end=weeks[1],
                        location=room,
                        mode="online" if "线上" in joined or "网络" in joined else "offline",
                    )
                )
        if lessons:
            break

    if not lessons:
        raise JwFetchError("未能从教务系统返回的课表中解析出课程，请检查课表页结构或改用文件导入。")
    return JwFetchResult(lessons=lessons, warnings=warnings, term_label=term_label)


class ZhengfangJwProvider(JwProvider):
    code = "zhengfang"
    name = "正方教务系统"
    school_hint = "正方教务管理系统（需在服务端配置 JW_ZHENGFANG_BASE_URL）"
    needs_captcha = True

    def __init__(
        self,
        *,
        base_url: str | None = None,
        flavor: str | None = None,
        login_path: str | None = None,
        timetable_path: str | None = None,
        captcha_path: str | None = None,
        school_name: str = "",
    ) -> None:
        """Build an adapter.

        With no arguments this keeps the original environment-driven behavior.
        The catalog passes per-school overrides, so one deployment can serve
        many schools instead of a single ``JW_ZHENGFANG_BASE_URL``.
        """

        self.school_name = school_name
        self.base_url = (
            os.getenv("JW_ZHENGFANG_BASE_URL", "") if base_url is None else base_url
        ).strip().rstrip("/")
        self.flavor = (
            os.getenv("JW_ZHENGFANG_FLAVOR", "auto") if flavor is None else flavor
        ).strip().lower() or "auto"
        default_login = "/xtgl/login_slogin.html" if self.flavor == "xtgl" else "/login.aspx"
        self.login_path = (
            os.getenv("JW_ZHENGFANG_LOGIN_PATH", default_login) if login_path is None else login_path
        ) or default_login
        self.timetable_path = (
            os.getenv("JW_ZHENGFANG_TIMETABLE_PATH", "/xskbcx.aspx")
            if timetable_path is None else timetable_path
        )
        self.captcha_path = (
            os.getenv("JW_ZHENGFANG_CAPTCHA_PATH", "") if captcha_path is None else captcha_path
        ).strip()
        self.timetable_gnmkdm = os.getenv("JW_ZHENGFANG_TIMETABLE_GNMKDM", "").strip()
        self.verify_path = os.getenv("JW_ZHENGFANG_VERIFY_PATH", "").strip()
        # auto: 老版门户默认要验证码，xtgl 门户默认不要（由登录页 dlsfbxyzm 决定）。
        captcha_env = os.getenv("JW_ZHENGFANG_CAPTCHA", "auto").strip().lower()
        if captcha_env in {"1", "true", "yes", "on"}:
            self.captcha_enabled = True
        elif captcha_env in {"0", "false", "no", "off"}:
            self.captcha_enabled = False
        else:
            self.captcha_enabled = self.flavor != "xtgl"
        self.enabled = bool(self.base_url)
        self.needs_captcha = self.enabled and self.captcha_enabled

    def setup_hint(self) -> str:
        if not self.base_url:
            return "尚未配置教务系统地址（JW_ZHENGFANG_BASE_URL）。请联系管理员，或先用演示教务系统体验。"
        if self.flavor == "xtgl" and not self.captcha_enabled:
            return f"已连接 {self.base_url}（新版 xtgl 门户），该门户登录通常不需要验证码。"
        return f"已连接 {self.base_url}。验证码为学校动态生成，每次登录前请刷新。"

    def _client(self) -> httpx.Client:
        if not self.base_url:
            raise JwConfigError("教务系统地址尚未配置，请联系管理员或改用文件导入。")
        return httpx.Client(
            base_url=self.base_url,
            timeout=httpx.Timeout(15.0, connect=8.0),
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; LearningSystemTimetableSync/1.0)"},
            verify=False,  # many campus 正方 systems use internal CA certificates
        )

    def prepare_captcha(self) -> dict | None:
        if not self.enabled or not self.captcha_enabled:
            return None
        client = self._client()
        try:
            page = client.get(self.login_path)
            page.raise_for_status()
            path = self.captcha_path or ("/kaptcha" if self._is_xtgl(page.text) else (self.verify_path or "/CheckCode.aspx"))
            image = client.get(path, params={"time": str(int(time.time() * 1000))})
            image.raise_for_status()
        except httpx.HTTPError as exc:
            client.close()
            raise JwFetchError(f"获取验证码失败：{exc}") from exc
        token = _remember(client)
        content_type = image.headers.get("content-type", "image/jpeg").split(";")[0]
        encoded = base64.b64encode(image.content).decode("ascii")
        return {"token": token, "image_data_url": f"data:{content_type};base64,{encoded}", "provider": self.code}

    @staticmethod
    def _is_xtgl(html: str) -> bool:
        """The xtgl portal identifies users by `yhm` and always posts a csrftoken."""

        return 'name="yhm"' in html and "csrftoken" in html

    def _login(self, account: str, password: str, captcha: str | None, session_token: str | None, client: httpx.Client) -> None:
        if not account or not password:
            raise JwAuthError("请输入学号和密码。")
        try:
            page = client.get(self.login_path)
            page.raise_for_status()
        except httpx.HTTPError as exc:
            raise JwFetchError(f"无法连接教务系统：{exc}") from exc
        if self._is_xtgl(page.text):
            self._login_xtgl(client, page.text, account, password, captcha)
            return
        if self.captcha_enabled and not (captcha or "").strip():
            raise JwAuthError("请输入验证码。")
        try:
            hidden = _hidden_fields(page.text)
            payload = dict(hidden)
            payload.update({
                "txtUserName": account,
                "TextBox1": account,
                "txtPassword": password,
                "TextBox2": password,
            })
            if self.captcha_enabled:
                payload["txtCheckCode"] = (captcha or "").strip()
                payload["TextBox3"] = (captcha or "").strip()
            payload.setdefault("Button1", "登 录")
            response = client.post(self.login_path, data=payload)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise JwFetchError(f"无法连接教务系统：{exc}") from exc
        body = response.text
        lowered = body.lower()
        if any(token in body for token in ("验证码错误", "用户名或密码错误", "密码错误", "用户名不存在")) or "error" in lowered and "login" in lowered:
            raise JwAuthError("学号、密码或验证码错误，请检查后重试。")
        if "xskbcx" not in lowered and "学生个人课表" not in body and "main" not in lowered:
            # Most 正方 systems redirect to a main frame after a successful login.
            if len(body) < 500 and "登录" in body:
                raise JwAuthError("登录未成功，请检查学号、密码或验证码。")

    def _login_xtgl(self, client: httpx.Client, html: str, account: str, password: str, captcha: str | None) -> None:
        """新版 xtgl 门户：csrftoken + 表单隐藏位回放，密码按门户 RSA 公钥加密。

        门户把 `mmsfjm`（密码是否加密）、`dlsfbxyzm`（是否必须验证码）放在表单
        之外，只给页面脚本判断用，不随表单提交；提交内容以表单自身字段为准。
        """

        parsed = _login_form(html)
        if parsed is None:
            raise JwFetchError("教务登录页结构无法识别（未找到用户名/密码表单），请联系管理员。")
        action, fields = parsed
        flags = _hidden_fields(html)
        needs_captcha = flags.get("dlsfbxyzm") == "1" or flags.get("mmsrddcshkzfs") == "0"
        if needs_captcha and not (captcha or "").strip():
            raise JwAuthError("该教务系统本次登录需要验证码，请先刷新验证码再重试。")
        payload = dict(fields)
        payload["yhm"] = account
        if flags.get("mmsfjm") == "1":
            try:
                key = client.get("/xtgl/login_getPublicKey.html", params={"time": str(int(time.time() * 1000))})
                key.raise_for_status()
                material = key.json()
                payload["mm"] = rsa_encrypt_password(material["modulus"], material["exponent"], password)
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                raise JwFetchError(f"获取教务系统加密公钥失败：{exc}") from exc
        else:
            payload["mm"] = password
        if (captcha or "").strip():
            payload["yzm"] = captcha.strip()
        try:
            response = client.post(action or self.login_path, data=payload)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise JwFetchError(f"无法连接教务系统：{exc}") from exc
        # 登录成功后门户跳转到菜单页；失败会重新渲染带 csrftoken 的登录页。
        still_login = "xtgl/login_slogin" in str(response.url) or 'id="csrftoken"' in response.text
        if still_login:
            message = _login_message(response.text)
            raise JwAuthError(message or "学号或密码错误，请检查后重试。")

    def verify(
        self,
        account: str,
        password: str,
        captcha: str | None = None,
        session_token: str | None = None,
    ) -> None:
        client = _restore(session_token) or self._client()
        try:
            self._login(account, password, captcha, session_token, client)
        finally:
            if not session_token:
                client.close()

    def fetch(
        self,
        account: str,
        password: str,
        semester_start: str,
        captcha: str | None = None,
        session_token: str | None = None,
    ) -> JwFetchResult:
        client = _restore(session_token) or self._client()
        try:
            self._login(account, password, captcha, session_token, client)
            monday = date.fromisoformat(semester_start)
            school_year = monday.year if monday.month >= 9 else monday.year - 1
            term = 1 if monday.month >= 9 else 2
            params = {"xh": account, "xn": f"{school_year}-{school_year + 1}", "xqm": "3" if term == 2 else "1"}
            if self.timetable_gnmkdm:
                params["gnmkdm"] = self.timetable_gnmkdm
            response = client.get(self.timetable_path, params=params)
            response.raise_for_status()
            response.encoding = response.apparent_encoding or response.encoding
            if self._is_xtgl(response.text):
                # 会话没建立起来时门户会把课表请求重定向回登录页，别误报成"课表解析失败"。
                raise JwFetchError("登录后课表页被重定向回登录页，请确认教务系统地址与登录方式配置正确。")
            return parse_timetable_html(response.text, monday, f"{school_year}-{school_year + 1} 第{term}学期")
        except httpx.HTTPError as exc:
            raise JwFetchError(f"拉取课表失败：{exc}") from exc
        finally:
            if not session_token:
                client.close()
