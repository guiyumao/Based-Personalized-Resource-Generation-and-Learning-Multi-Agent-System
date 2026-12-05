"""UI 回归门禁判定（纯函数，不依赖浏览器或服务）。

读取 ui_inspect.cjs 产出的 report.json，把"页面看起来没崩"翻译成
可判定的业务断言。之所以独立成模块，是为了能用构造的故障报告做
故障注入对拍——不需要真的起服务、造脏数据。

用法：
    python scripts/ui_regression_assert.py [artifacts/ui-inspect]
    退出码 0=全绿，1=有失败。
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "artifacts" / "ui-inspect"
MIN_CONTENT = 40          # 主内容区少于 40 字视为空白页（侧边栏已排除）
ABSURD_MINUTES = 180      # 运行时长超过 3 小时视为异常（演示任务不可能跑这么久）
MAX_OVERFLOW = 20         # 横向溢出超过 20px 视为布局缺陷

_DURATION_RE = re.compile(r"(?:已运行|已进行)\s*([\d,]+)\s*(分|分钟|小时|秒)")
_ROLES = ("student", "teacher", "admin")

# 这些页面无数据是合理的空状态，只告警不判失败。
_ALLOW_EMPTY = {
    "favorites", "mistakes", "qa", "notifications", "transcripts",
    "maintenance", "settings", "review", "checkin", "study-tools",
}


def duration_minutes(text: str) -> float:
    """从 '已运行 40235 分 23 秒' 提取分钟数；无匹配返回 0。"""
    m = _DURATION_RE.search(text or "")
    if not m:
        return 0.0
    value = int(m.group(1).replace(",", ""))
    unit = m.group(2)
    if "小时" in unit:
        return float(value * 60)
    if "分" in unit:
        return float(value)
    return value / 60.0


def evaluate_page(row: dict[str, Any], role: str) -> dict[str, Any]:
    """对单页巡检结果应用断言，返回带 failures/warnings 的判定行。"""
    failures: list[str] = []
    warnings: list[str] = []
    name = row.get("name", "?")

    if row.get("stuckLoading"):
        failures.append("页面卡在加载态超过 8 秒（异步数据未落地）")

    content_len = row.get("contentTextLen")
    if content_len is None:  # 兼容旧报告：退回整页文本，但标记不可靠
        content_len = row.get("textLen", 0)
        warnings.append("报告缺少主内容区文本，改用整页文本判定（不可靠）")
    if content_len < MIN_CONTENT:
        failures.append(f"主内容区仅 {content_len} 字（疑似空白页或加载失败）")

    dur = row.get("durationText") or ""
    minutes = duration_minutes(dur)
    if minutes > ABSURD_MINUTES:
        failures.append(f"显示荒谬运行时长：{dur.strip()}")

    for word in row.get("errorWords") or []:
        failures.append(f"页面出现错误文案「{word}」")

    # ERR_ABORTED 是巡检翻页导致组件卸载取消请求，不计为缺陷（兼容旧报告）。
    for err in row.get("errors") or []:
        if "ERR_ABORTED" in err:
            continue
        failures.append("浏览器错误：" + err[:180])

    overflow = row.get("overflowX", 0) or 0
    if overflow > MAX_OVERFLOW:
        failures.append(f"横向溢出 {overflow}px")

    landed, route = row.get("landed"), row.get("route")
    if landed and route and landed != route:
        warnings.append(f"路由重定向 {route} → {landed}")

    if row.get("emptyHint") and name not in _ALLOW_EMPTY:
        warnings.append("页面显示「暂无数据」")

    # 页面可能用 el-table，也可能用卡片列表；取最大值作为"数据项"辅助信号。
    data_items = max(row.get("tableRows", 0) or 0, row.get("cards", 0) or 0)
    return {
        "role": role,
        "name": name,
        "route": row.get("route", ""),
        "contentLen": content_len,
        "dataItems": data_items,
        "durationText": dur,
        "aborted": len(row.get("aborted") or []),
        "shot": row.get("shot", ""),
        "failures": failures,
        "warnings": warnings,
        "passed": not failures,
    }


def evaluate_report(report: dict[str, Any]) -> dict[str, Any]:
    """对单角色报告判定；登录失败本身即失败。"""
    role = report.get("role", "?")
    rows = [evaluate_page(r, role) for r in report.get("results", [])]
    failures: list[str] = []
    if not report.get("loginOk"):
        failures.append(f"{role} 角色登录失败")
    for err in report.get("globalErrors") or []:
        if "ERR_ABORTED" in err:
            continue
        failures.append(f"{role} 全局错误：" + err[:180])
    return {
        "role": role,
        "account": report.get("account", ""),
        "loginOk": bool(report.get("loginOk")),
        "pages": len(rows),
        "passes": sum(1 for r in rows if r["passed"]),
        "failures": failures,
        "rows": rows,
        "passed": not failures and all(r["passed"] for r in rows),
    }


def evaluate_all(out_dir: Path = DEFAULT_OUT, only_roles: tuple[str, ...] | None = None) -> dict[str, Any]:
    """汇总报告，产出统一门禁结果。only_roles 用于子集模式只判定本次角色。"""
    selected = tuple(only_roles) if only_roles else _ROLES
    roles = []
    for role in selected:
        path = out_dir / role / "report.json"
        if not path.exists():
            roles.append({
                "role": role, "loginOk": False, "pages": 0, "passes": 0,
                "failures": [f"缺少报告 {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}"],
                "rows": [], "passed": False,
            })
            continue
        try:
            roles.append(evaluate_report(json.loads(path.read_text(encoding="utf-8"))))
        except Exception as exc:  # 报告损坏也要能被门禁抓住
            roles.append({
                "role": role, "loginOk": False, "pages": 0, "passes": 0,
                "failures": [f"报告解析失败：{exc}"], "rows": [], "passed": False,
            })

    failed = [r for r in roles if not r["passed"]]
    warning_pages = [r for role in roles for r in role["rows"] if r["warnings"]]
    total_pages = sum(r["pages"] for r in roles)
    passed_pages = sum(r["passes"] for r in roles)
    return {
        "generatedAt": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "passed": not failed,
        "summary": {
            "roles": len(roles),
            "rolesPassed": len(roles) - len(failed),
            "pages": total_pages,
            "pagesPassed": passed_pages,
            "pagesFailed": total_pages - passed_pages,
            "pagesWithWarnings": len(warning_pages),
        },
        "roles": roles,
    }


def main() -> int:
    import json
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    result = evaluate_all(out_dir)
    print(json.dumps(result["summary"], ensure_ascii=False))
    for role in result["roles"]:
        if not role["passed"]:
            for f in role["failures"]:
                print(f"FAIL [{role['role']}] {f}")
            for row in role["rows"]:
                for f in row["failures"]:
                    print(f"FAIL [{role['role']}/{row['name']}] {f}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
