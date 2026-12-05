"""UI 回归门禁断言单测，含故障注入对拍。

这些测试不启动浏览器/服务，直接用构造的巡检事实验证：
正常页放行、三类真实缺陷被抓住、巡检翻页噪声不误报。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from ui_regression_assert import duration_minutes, evaluate_all, evaluate_page, evaluate_report  # noqa: E402


def good_page(**overrides):
    row = {
        "name": "dashboard", "route": "/student/dashboard", "contentTextLen": 800,
        "durationText": "", "stuckLoading": False, "errorWords": [], "errors": [],
        "aborted": ["[reqfail net::ERR_ABORTED] http://127.0.0.1:8001/x"],
        "overflowX": 0, "landed": "/student/dashboard", "tableRows": 5, "shot": "",
    }
    row.update(overrides)
    return row


def good_report(rows=None):
    return {
        "role": "student", "account": "demo_s01", "loginOk": True,
        "results": rows if rows is not None else [good_page()], "globalErrors": [],
    }


def test_duration_parsing():
    assert duration_minutes("已运行 40235 分 23 秒 · 暂无可用的百分比进度") == 40235.0
    assert duration_minutes("已进行 2 小时 5 分") == 120.0
    assert duration_minutes("已运行 5 分 10 秒") == 5.0
    assert duration_minutes("") == 0.0


def test_normal_page_passes_despite_aborted_noise():
    result = evaluate_page(good_page(), "student")
    assert result["passed"] is True
    assert result["aborted"] == 1
    assert result["failures"] == []


def test_stuck_loading_is_caught():
    result = evaluate_page(good_page(stuckLoading=True), "teacher")
    assert result["passed"] is False
    assert any("卡在加载态" in f for f in result["failures"])


def test_empty_main_content_is_caught_even_when_body_has_sidebar_text():
    # 侧边栏让 body.textLen=1200，但主内容区空——旧判定会假通过。
    result = evaluate_page(good_page(contentTextLen=0, textLen=1200), "student")
    assert result["passed"] is False
    assert any("空白页" in f for f in result["failures"])


def test_absurd_duration_is_caught():
    result = evaluate_page(good_page(durationText="已运行 40235 分 23 秒"), "student")
    assert result["passed"] is False
    assert any("荒谬运行时长" in f for f in result["failures"])


def test_short_duration_is_allowed():
    assert evaluate_page(good_page(durationText="已运行 5 分 10 秒"), "student")["passed"] is True


def test_error_words_and_browser_errors_are_caught():
    result = evaluate_page(good_page(
        errorWords=["加载失败"],
        errors=["[console] TypeError: cannot read property", "[http 500] http://127.0.0.1:8005/x"],
    ), "teacher")
    assert any("加载失败" in f for f in result["failures"])
    assert any("浏览器错误" in f for f in result["failures"])


def test_legacy_aborted_error_is_still_ignored():
    result = evaluate_page(good_page(errors=["[reqfail net::ERR_ABORTED] http://127.0.0.1:8001/x"]), "student")
    assert result["passed"] is True


def test_login_failure_fails_role():
    report = good_report()
    report["loginOk"] = False
    result = evaluate_report(report)
    assert result["passed"] is False
    assert any("登录失败" in f for f in result["failures"])


def test_fault_injection_all_three_defects_detected(tmp_path: Path):
    """故障注入对拍：三类缺陷同时注入，门禁必须失败并逐条列出。"""
    injected = [
        good_page(name="schedule", stuckLoading=True),
        good_page(name="classes", contentTextLen=5),
        good_page(name="dashboard", durationText="已运行 40235 分 23 秒"),
    ]
    for role in ("student", "teacher", "admin"):
        d = tmp_path / role
        d.mkdir()
        data = injected if role == "student" else [good_page()]
        (d / "report.json").write_text(json.dumps(good_report(data), ensure_ascii=False), encoding="utf-8")

    result = evaluate_all(tmp_path)
    assert result["passed"] is False
    assert result["summary"]["pagesFailed"] == 3
    texts = " | ".join(f for r in result["roles"] for row in r["rows"] for f in row["failures"])
    assert "卡在加载态" in texts
    assert "空白页" in texts
    assert "荒谬运行时长" in texts


def test_clean_reports_pass_gate(tmp_path: Path):
    for role in ("student", "teacher", "admin"):
        d = tmp_path / role
        d.mkdir()
        (d / "report.json").write_text(json.dumps(good_report(), ensure_ascii=False), encoding="utf-8")
    result = evaluate_all(tmp_path)
    assert result["passed"] is True
    assert result["summary"]["pagesFailed"] == 0


def test_missing_report_fails_gate(tmp_path: Path):
    result = evaluate_all(tmp_path)
    assert result["passed"] is False
    assert any("缺少报告" in f for r in result["roles"] for f in r["failures"])


def test_assert_module_exit_code_on_fault(tmp_path: Path, monkeypatch, capsys):
    """直接验证门禁退出码语义：故障报告 → 非零。"""
    from ui_regression_assert import main as assert_main

    d = tmp_path / "student"
    d.mkdir()
    (d / "report.json").write_text(json.dumps(good_report([
        good_page(durationText="已运行 40235 分 23 秒")
    ]), ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["ui_regression_assert.py", str(tmp_path)])
    code = assert_main()
    assert code == 1
    out = capsys.readouterr().out
    assert "荒谬运行时长" in out
