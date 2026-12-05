"""UI 回归门禁一键入口：起服务 → 巡检三端 → 断言 → JSON/HTML 报告。

用法：
    python scripts/run_ui_regression.py              # 全量三端
    python scripts/run_ui_regression.py --roles student teacher
    python scripts/run_ui_regression.py --no-start   # 服务已在跑，只巡检

退出码：0=全绿，1=有失败（可直接接 CI / 批处理）。
产物：artifacts/ui-inspect/regression-report.json / .html / regression-run.log
"""
from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from ui_regression_assert import ROOT, evaluate_all

OUT = ROOT / "artifacts" / "ui-inspect"
ALLINONE = ROOT / "scripts" / "ui_inspect_allinone.py"


def run_inspection(roles: list[str], no_start: bool) -> tuple[int, str]:
    """采集层：复用 all-in-one 脚本起停服务并跑浏览器巡检。"""
    if no_start:
        cmd = ["node", str(ROOT / "scripts" / "ui_inspect.cjs"), "all" if len(roles) == 3 else roles[0]]
        print("[回归] 复用已运行服务，直接巡检：" + " ".join(cmd))
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=900)
        return r.returncode, r.stdout + ("\nSTDERR:\n" + r.stderr if r.stderr else "")

    # all-in-one 只接受单角色或 all；多角色子集逐个跑，每次独立起停，保证隔离。
    arg = "all" if len(roles) == 3 else roles[0]
    code = 0
    log: list[str] = []
    for role in ([arg] if arg == "all" else roles):
        cmd = [sys.executable, str(ALLINONE), role]
        print(f"[回归] 启动并巡检 {role} ...")
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=900)
        log.append(f"===== {role} (exit={r.returncode}) =====\n{r.stdout}")
        if r.stderr:
            log.append(f"--- stderr ---\n{r.stderr[:4000]}")
        code = code or r.returncode
    return code, "\n".join(log)


def render_html(result: dict, log: str) -> str:
    s = result["summary"]
    ok = result["passed"]
    badge = "PASS · 全绿" if ok else "FAIL · 存在缺陷"

    cards = "".join(
        f'<div class="card"><div class="n">{v}</div><div class="l">{k}</div></div>'
        for k, v in [
            ("角色通过", f'{s["rolesPassed"]}/{s["roles"]}'),
            ("页面通过", f'{s["pagesPassed"]}/{s["pages"]}'),
            ("失败页面", s["pagesFailed"]),
            ("告警页面", s["pagesWithWarnings"]),
        ]
    )

    failure_rows = []
    for role in result["roles"]:
        for f in role["failures"]:
            failure_rows.append((role["role"], "全局", f))
        for row in role["rows"]:
            for f in row["failures"]:
                failure_rows.append((role["role"], row["name"], f))
    failures_html = (
        '<table><thead><tr><th>角色</th><th>页面</th><th>失败原因</th></tr></thead><tbody>'
        + "".join(
            f"<tr><td>{html.escape(a)}</td><td>{html.escape(b)}</td><td>{html.escape(c)}</td></tr>"
            for a, b, c in failure_rows
        )
        + "</tbody></table>"
        if failure_rows
        else '<p class="ok-note">无失败项。</p>'
    )

    role_sections = []
    for role in result["roles"]:
        rows_html = []
        for row in role["rows"]:
            status = "✓" if row["passed"] else "✗"
            cls = "pass" if row["passed"] else "fail"
            notes = list(row["failures"]) + ["[告警] " + w for w in row["warnings"]]
            note = html.escape(" / ".join(notes)) if notes else "—"
            shot = row.get("shot", "")
            link = ""
            if shot and (OUT / ".." / ".." / shot).exists():
                rel = os.path.relpath((ROOT / shot).resolve(), OUT.resolve()).replace("\\", "/")
                link = f'<a href="{html.escape(rel)}" target="_blank">截图</a>'
            rows_html.append(
                f'<tr class="{cls}"><td>{status}</td><td>{html.escape(row["name"])}</td>'
                f'<td>{html.escape(row["route"])}</td><td>{row["contentLen"]}</td>'
                f'<td>{row["dataItems"]}</td><td>{html.escape(row["durationText"] or "—")}</td>'
                f'<td>{link}</td><td class="note">{note}</td></tr>'
            )
        role_sections.append(
            f'<h2>{html.escape(role["role"])} <small>{html.escape(role["account"])} · '
            f'{role["passes"]}/{role["pages"]} 页通过</small></h2>'
            "<table><thead><tr><th></th><th>页面</th><th>路由</th><th>主内容字数</th>"
            "<th>数据项</th><th>时长文案</th><th>证据</th><th>说明</th></tr></thead><tbody>"
            + "".join(rows_html)
            + "</tbody></table>"
        )

    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>UI 回归门禁报告</title>
<style>
:root {{ --bg:#f5f7fa; --panel:#fff; --text:#1f2937; --muted:#6b7280;
  --pass:#08916b; --fail:#c62828; --line:#e5e7eb; --accent:#2563eb; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; padding:28px; background:var(--bg); color:var(--text);
  font:14px/1.6 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif; }}
.wrap {{ max-width:1240px; margin:0 auto; }}
h1 {{ margin:0 0 4px; font-size:24px; }}
h2 {{ margin:28px 0 10px; font-size:17px; }}
h2 small {{ font-weight:400; color:var(--muted); font-size:12px; }}
.badge {{ display:inline-block; padding:3px 12px; border-radius:12px; color:#fff;
  font-weight:600; font-size:13px; background:{'var(--pass)' if ok else 'var(--fail)'}; }}
.meta {{ color:var(--muted); margin:8px 0 20px; font-size:12px; }}
.cards {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:22px; }}
.card {{ background:var(--panel); border:1px solid var(--line); border-radius:10px;
  padding:14px 16px; }}
.card .n {{ font-size:22px; font-weight:700; }}
.card .l {{ color:var(--muted); font-size:12px; }}
table {{ width:100%; border-collapse:collapse; background:var(--panel);
  border:1px solid var(--line); border-radius:8px; overflow:hidden; }}
th,td {{ padding:8px 10px; border-bottom:1px solid var(--line); text-align:left;
  vertical-align:top; font-size:12px; }}
th {{ background:#eef2f7; font-weight:600; white-space:nowrap; }}
tr.fail {{ background:#fff5f5; }}
tr.pass td:first-child {{ color:var(--pass); font-weight:700; }}
tr.fail td:first-child {{ color:var(--fail); font-weight:700; }}
.note {{ max-width:480px; color:#7f1d1d; }}
.ok-note {{ color:var(--pass); }}
a {{ color:var(--accent); text-decoration:none; }}
details {{ margin-top:24px; }}
summary {{ cursor:pointer; color:var(--muted); }}
pre {{ background:var(--panel); border:1px solid var(--line); border-radius:8px;
  padding:12px; max-height:360px; overflow:auto; white-space:pre-wrap; font-size:11px; }}
</style></head><body><div class="wrap">
<h1>UI 回归门禁报告 <span class="badge">{badge}</span></h1>
<div class="meta">生成时间 {html.escape(result["generatedAt"])} · 判定口径：卡加载 / 主内容非空 / 荒谬时长 / 浏览器错误 / 布局溢出</div>
<div class="cards">{cards}</div>
<h2>失败明细</h2>{failures_html}
{''.join(role_sections)}
<details><summary>采集层日志</summary><pre>{html.escape(log[-12000:])}</pre></details>
</div></body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser(description="UI 回归门禁：三端巡检 + 业务断言")
    ap.add_argument("--roles", nargs="+", choices=["student", "teacher", "admin"], default=["all"])
    ap.add_argument("--no-start", action="store_true", help="服务已在运行，跳过起停")
    args = ap.parse_args()
    roles = ["student", "teacher", "admin"] if args.roles == ["all"] else args.roles

    started = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    collect_code, log = run_inspection(roles, args.no_start)
    (OUT / "regression-run.log").write_text(log, encoding="utf-8")

    result = evaluate_all(OUT, only_roles=tuple(roles))
    result["collectorExitCode"] = collect_code
    result["durationSec"] = round(time.time() - started, 1)
    (OUT / "regression-report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "regression-report.html").write_text(render_html(result, log), encoding="utf-8")

    s = result["summary"]
    print(f"[回归] {s['rolesPassed']}/{s['roles']} 角色通过，"
          f"{s['pagesPassed']}/{s['pages']} 页面通过，耗时 {result['durationSec']}s")
    if collect_code:
        print(f"[回归] 采集层退出码 {collect_code}（登录失败或服务未就绪）")
    for role in result["roles"]:
        for f in role["failures"]:
            print(f"FAIL [{role['role']}] {f}")
        for row in role["rows"]:
            for f in row["failures"]:
                print(f"FAIL [{role['role']}/{row['name']}] {f}")
    print(f"[回归] 报告：{(OUT / 'regression-report.html').relative_to(ROOT)}")
    return 0 if result["passed"] and not collect_code else 1


if __name__ == "__main__":
    sys.exit(main())
