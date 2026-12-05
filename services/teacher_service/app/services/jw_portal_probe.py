"""Probe a school's academic-system (教务系统) portal.

The rule is strict on purpose: a school directory row may only point at the
school's *academic system* login page. The school homepage (``www.*``) and the
教务处 news site (``jwc.*`` with no login form) are **not** portals — students
cannot pull a timetable from them — so they are rejected and reported as
"需人工确认教务系统入口".

Both the bulk CLI (``scripts/jw_catalog_discover.py``) and the administrator's
"探测并收录" action use this module so there is exactly one definition of
"what counts as a portal".
"""

from __future__ import annotations

import re
import time
from urllib.parse import urlparse

import httpx

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)

# Host prefixes Chinese universities use for the academic system itself.
PORTAL_HOST_PREFIXES = (
    "jwxt", "jwglxt", "jwgl", "jw", "jwb", "jwk",
    # 部分学校把教务系统放在这些品牌主机名下
    "jwc", "dean", "xk", "xkw", "eams", "bksjw", "zhjwxk", "zdbk",
    "jsxsd", "cer", "urp", "jwxtgl", "jxgl",
)

# Login paths of the common vendor products (正方 xtgl / 正方 legacy / 强智 / URP).
LOGIN_PATHS = (
    "/jwglxt/xtgl/login_slogin.html",
    "/xtgl/login_slogin.html",
    "/login.aspx",
    "/jsxsd/",
    "/jwglxt/",
)

ACADEMIC_HINTS = ("教务", "教学管理", "选课", "课表", "URP", "强智", "正方", "学分制", "综合教务")
SSO_HINTS = ("统一身份认证", "统一认证", "CAS", "身份认证平台", "电子身份服务", "用户电子身份", "一站式")
LOGIN_FIELD_HINTS = ('name="yhm"', "txtusername", 'name="username"', 'id="username"', 'name="account"', 'name="xh"')
# Pages that are the school's public site rather than the running system.
OFFICIAL_SITE_HINTS = ("新闻网", "学校简介", "招生网", "教务处", "教务部", "本科生院", "研究生院")

SYSTEM_TYPES: dict[str, dict] = {
    "zhengfang_xtgl": {
        "name": "正方教务系统（新版 xtgl）",
        "provider": "zhengfang",
        "flavor": "xtgl",
        "sync_supported": True,
    },
    "zhengfang_legacy": {
        "name": "正方教务系统（老版）",
        "provider": "zhengfang",
        "flavor": "legacy",
        "sync_supported": True,
    },
    "qiangzhi": {"name": "强智科技教务系统", "provider": None, "flavor": None, "sync_supported": False},
    "urp": {"name": "金智 URP 教务系统", "provider": None, "flavor": None, "sync_supported": False},
    "sso": {"name": "学校统一身份认证入口", "provider": None, "flavor": None, "sync_supported": False},
    "generic": {"name": "学校教务管理系统", "provider": None, "flavor": None, "sync_supported": False},
}


def system_name(code: str) -> str:
    return SYSTEM_TYPES.get(code, {}).get("name", "")


def sync_supported(code: str) -> bool:
    return bool(SYSTEM_TYPES.get(code, {}).get("sync_supported"))


def _decode(raw: bytes, content_type: str) -> str:
    """Chinese campus portals mix UTF-8 and GBK; decode defensively."""

    charset = ""
    match = re.search(r"charset=([\w-]+)", content_type or "", flags=re.I)
    if match:
        charset = match.group(1).lower()
    for candidate in (charset, "utf-8", "gb18030"):
        if not candidate:
            continue
        try:
            text = raw.decode(candidate)
        except (UnicodeDecodeError, LookupError):
            continue
        if text.count("\ufffd") <= max(2, len(text) // 200):
            return text
    return raw.decode("utf-8", errors="ignore")


def _title(html: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.S | re.I)
    return re.sub(r"\s+", " ", match.group(1)).strip()[:80] if match else ""


def classify(html: str, url: str = "") -> tuple[str, bool, str]:
    """Classify a fetched page.

    Returns ``(system_code, is_portal_login_page, reason)``. ``is_portal_login_page``
    is True only for a page that carries an actual credential form belonging to an
    academic system; official sites and 教务处 news pages return False.
    """

    lowered = html.lower()
    has_password = 'type="password"' in lowered or "type=password" in lowered
    has_field = any(token in lowered for token in LOGIN_FIELD_HINTS)
    academic = any(token in html for token in ACADEMIC_HINTS)
    sso = any(token in html for token in SSO_HINTS)
    title = _title(html)
    official_title = any(token in title for token in OFFICIAL_SITE_HINTS) and not any(
        token in title for token in ("教务系统", "教学管理", "登录", "选课", "统一身份")
    )
    host = urlparse(url).netloc.lower()
    prefix = host.split(".")[0]
    on_official_host = prefix == "www" or (prefix not in PORTAL_HOST_PREFIXES and host.count(".") == 2)

    if official_title:
        return "", False, "学校官网/教务处站点，不是教务系统登录页"
    if not (has_password or has_field):
        return "", False, "页面没有登录表单（学校官网/教务处主页，不是教务系统）"
    if on_official_host and not academic:
        return "", False, "学校官网页面，不是教务系统入口"
    if 'name="yhm"' in lowered and "csrftoken" in lowered:
        return "zhengfang_xtgl", True, "新版正方 xtgl 登录页"
    if ("txtusername" in lowered or "xskbcx" in lowered) and academic:
        return "zhengfang_legacy", True, "老版正方 ASP.NET 登录页"
    if "jsxsd" in lowered or "强智" in html:
        return "qiangzhi", True, "强智教务系统登录页"
    if "urp" in lowered and has_password:
        return "urp", True, "金智 URP 教务系统登录页"
    if academic and has_password:
        return "generic", True, "教务系统登录页（未识别厂商）"
    # Some portals render the credential form with JavaScript, so the raw HTML
    # has no password input. On a dedicated academic-system host with an
    # unambiguous 教务系统/教学管理 title this is still the right entry.
    academic_host = prefix in ("jwxt", "jwglxt", "jwgl", "jw", "bksjw", "zhjwxk", "zdbk", "eams")
    if academic_host and any(token in title for token in ("教务系统", "教学管理", "选课")):
        return "generic", True, "教务系统入口（登录表单由脚本渲染，需人工确认）"
    if sso and not official_title:
        return "sso", True, "学校统一身份认证（教务入口需登录后确认）"
    return "", False, "页面更像学校官网/教务处站点，不是教务系统登录页"


def candidate_urls(domain: str) -> list[str]:
    """Expand a school's official domain into conventional portal host/path pairs."""

    domain = str(domain or "").strip().lower().lstrip(".")
    if not domain:
        return []
    urls = [f"https://{prefix}.{domain}/" for prefix in PORTAL_HOST_PREFIXES]
    for prefix in ("jwxt", "jwglxt", "jwgl", "jw", "jwc", "dean", "bksjw"):
        for path in LOGIN_PATHS:
            urls.append(f"https://{prefix}.{domain}{path}")
    urls.extend(
        [
            f"https://{domain}/jwglxt/xtgl/login_slogin.html",
            f"https://{domain}/jwxt/",
            f"https://jwc.{domain}/jwglxt/xtgl/login_slogin.html",
        ]
    )
    return urls


def probe(url: str, timeout: float = 12.0) -> dict:
    """Fetch one candidate URL and classify it."""

    started = time.time()
    result = {
        "url": url,
        "status": 0,
        "final_url": "",
        "title": "",
        "system_code": "",
        "login": False,
        "reason": "",
        "error": "",
    }
    try:
        with httpx.Client(
            timeout=httpx.Timeout(timeout, connect=6.0),
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
            verify=False,  # campus systems often use an internal CA
        ) as client:
            response = client.get(url)
        result["status"] = response.status_code
        result["final_url"] = str(response.url)
        body = _decode(response.content[:200000], response.headers.get("content-type", ""))
        result["title"] = _title(body)
        code, is_login, reason = classify(body, str(response.url))
        result.update(system_code=code, login=is_login, reason=reason)
    except httpx.HTTPError as exc:
        result["error"] = type(exc).__name__
    result["elapsed"] = round(time.time() - started, 2)
    return result


def _rank(item: dict) -> tuple:
    """Prefer a real login form on a dedicated academic-system host."""

    host = urlparse(item["url"]).netloc.split(":")[0]
    prefix = host.split(".")[0]
    dedicated = prefix in ("jwxt", "jwglxt", "jwgl")
    existing_host = prefix.startswith("jw") or prefix.startswith("bksjw") or prefix == "jwxt"
    return (
        0 if item["login"] else 1,
        item["system_code"] != "zhengfang_xtgl",
        item["system_code"] in ("sso", "generic"),
        0 if dedicated else 1,
        0 if existing_host else 1,
        0 if item["url"].count("/") > 3 else 1,
        item["elapsed"],
    )


def discover(domain: str, workers: int = 8) -> dict:
    """Probe every conventional candidate for one school and pick the portal.

    Returns ``{"status": "verified"|"unverified", ...}`` — ``verified`` only when
    a genuine academic-system login page answered.
    """

    import concurrent.futures as futures

    urls = candidate_urls(domain)
    if not urls:
        return {"status": "unverified", "reason": "缺少学校域名", "domain": domain}
    with futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(probe, urls))
    accepted = sorted([item for item in results if item["login"]], key=_rank)
    if not accepted:
        best = sorted(results, key=lambda item: (item["status"] not in (200, 301, 302), item["elapsed"]))[0]
        return {
            "status": "unverified",
            "domain": domain,
            "attempted": len(results),
            "reason": best["error"] or best["reason"] or f"HTTP {best['status']}",
        }
    best = accepted[0]
    parsed = urlparse(best["final_url"])
    return {
        "status": "verified",
        "domain": domain,
        "system_code": best["system_code"],
        "base_url": f"{parsed.scheme}://{parsed.netloc}",
        "login_path": parsed.path or "/",
        "title": best["title"],
        "http_status": best["status"],
        "attempted": len(results),
        "alternatives": [
            {"system_code": item["system_code"], "url": item["final_url"], "title": item["title"]}
            for item in accepted[1:4]
        ],
    }


__all__ = [
    "SYSTEM_TYPES",
    "candidate_urls",
    "classify",
    "discover",
    "probe",
    "sync_supported",
    "system_name",
]
