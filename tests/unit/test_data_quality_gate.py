"""数据质量门禁判定单测（纯函数，不连库不检索）。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from data_quality_diagnose import gate_failures  # noqa: E402


def healthy_data():
    return {
        "index_available": True,
        "summary": {
            "coverage_ratio": 1.0,
            "ready_ratio": 1.0,
            "retrieval_hit_ratio": 1.0,
        },
        "subjects": [{"code": "data_structures"}],
        "stale_active_versions": [],
    }


def test_healthy_data_passes():
    assert gate_failures(healthy_data(), {
        "coverage_ratio": 1.0, "ready_ratio": 1.0, "retrieval_hit_ratio": 1.0,
    }) == []


def test_low_coverage_is_caught():
    d = healthy_data()
    d["summary"]["coverage_ratio"] = 0.8
    f = gate_failures(d, {"coverage_ratio": 1.0, "ready_ratio": 1.0, "retrieval_hit_ratio": 1.0})
    assert any("coverage" in x for x in f)


def test_index_unavailable_is_caught():
    d = healthy_data()
    d["index_available"] = False
    assert any("索引不可用" in x for x in gate_failures(d, {
        "coverage_ratio": 1.0, "ready_ratio": 1.0, "retrieval_hit_ratio": 1.0,
    }))


def test_stale_versions_are_caught():
    d = healthy_data()
    d["stale_active_versions"] = [{"id": 1, "point": "x", "reason": "FILE_MISSING"}]
    assert any("旧占位" in x for x in gate_failures(d, {
        "coverage_ratio": 1.0, "ready_ratio": 1.0, "retrieval_hit_ratio": 1.0,
    }))


def test_per_metric_thresholds():
    d = healthy_data()
    d["summary"]["retrieval_hit_ratio"] = 0.95
    # 命中率放宽到 0.9 应放行，其余保持 1.0
    assert gate_failures(d, {
        "coverage_ratio": 1.0, "ready_ratio": 1.0, "retrieval_hit_ratio": 0.9,
    }) == []
