"""Tests for the offline deterministic embedding injected in no-cost runs."""

from __future__ import annotations

import math


def _load():
    import sys
    from pathlib import Path

    guard_dir = Path(__file__).resolve().parents[2] / "scripts" / "no_cost_runtime"
    if str(guard_dir) not in sys.path:
        sys.path.insert(0, str(guard_dir))
    from deterministic_embedding import DeterministicEmbedding

    return DeterministicEmbedding


def test_deterministic_same_text_same_vector():
    DeterministicEmbedding = _load()
    ef = DeterministicEmbedding()
    a = ef(["极限的定义"])[0]
    b = ef(["极限的定义"])[0]
    assert a == b


def test_vector_is_normalized_and_nonzero():
    DeterministicEmbedding = _load()
    vec = DeterministicEmbedding()(["数据库事务 ACID"])[0]
    assert len(vec) == 256
    norm = math.sqrt(sum(v * v for v in vec))
    assert abs(norm - 1.0) < 1e-6


def test_chinese_and_english_produce_distinct_nonempty_vectors():
    DeterministicEmbedding = _load()
    ef = DeterministicEmbedding()
    zh = ef(["操作系统进程调度"])[0]
    en = ef(["process scheduling"])[0]
    assert any(v for v in zh) and any(v for v in en)
    assert zh != en


def test_similar_text_vectors_are_closer_than_unrelated():
    DeterministicEmbedding = _load()
    ef = DeterministicEmbedding()

    def cosine(a, b):
        return sum(x * y for x, y in zip(a, b))

    base = ef(["列表推导式可以一行创建列表"])[0]
    similar = ef(["列表推导式一行创建列表"])[0]
    unrelated = ef(["量子色动力学与夸克"])[0]
    assert cosine(base, similar) > cosine(base, unrelated)


def test_batch_and_single_form_consistent():
    DeterministicEmbedding = _load()
    ef = DeterministicEmbedding()
    batch = ef(["第一句", "第二句"])
    assert len(batch) == 2
    assert batch[0] == ef("第一句")[0]


def test_chroma_protocol_surface():
    DeterministicEmbedding = _load()
    ef = DeterministicEmbedding()
    assert ef.name()
    assert ef.get_config()["dim"] == 256
    assert isinstance(ef.is_legacy(), bool)
    assert ef.default_space() == "cosine"
    assert "cosine" in ef.supported_spaces()
    rebuilt = DeterministicEmbedding.build_from_config(ef.get_config())
    assert isinstance(rebuilt, DeterministicEmbedding)
