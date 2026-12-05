"""Offline, deterministic embedding function for no-cost test runs.

The production ``rag.py`` explicitly configures Chroma with
``ONNXMiniLM_L6_V2`` so the thin HTTP client keeps the same MiniLM vector
space. That embedding downloads an ONNX model on first use, which the no-cost
guard correctly blocks (no external network). End-to-end knowledge tests still
need a real, functioning embedding so Chroma can index and retrieve documents
and the publication ``verify()`` step can see its own file.

This module supplies a dependency-free replacement: a normalized bag of
character n-gram hashes. It is deterministic, works for Chinese and English,
needs no model download, and produces a stable vector space shared by document
and query text. It is injected only into guarded no-cost Python processes by
``guard.py``; production code is never modified.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any

_VECTOR_DIM = 256
_NGRAM_SIZES = (1, 2, 3)


class DeterministicEmbedding:
    """Chroma-compatible embedding using hashed character n-grams.

    Implements the ``EmbeddingFunction`` protocol surface Chroma 1.x expects
    (``__call__``, ``name``, ``get_config``, ``build_from_config``) so a
    persistent collection can serialize/deserialize its configuration.
    """

    def __call__(self, input: Any) -> list[list[float]]:
        # Chroma passes a list of strings (Documents). Be tolerant of a single
        # str too so direct calls in tests cannot break the guard injection.
        texts = [input] if isinstance(input, str) else list(input)
        return [self._embed_one(text) for text in texts]

    # Chroma also calls embed_query for query_texts when present.
    def embed_query(self, input: Any) -> list[list[float]]:
        return self(input)

    @staticmethod
    def _embed_one(text: str) -> list[float]:
        vector = [0.0] * _VECTOR_DIM
        normalized = "".join(str(text).lower().split())
        if not normalized:
            normalized = " "
        token_counts: dict[int, int] = {}
        for n in _NGRAM_SIZES:
            for start in range(0, max(1, len(normalized) - n + 1)):
                gram = normalized[start : start + n]
                if len(gram) < n:
                    continue
                slot = int.from_bytes(hashlib.blake2b(gram.encode("utf-8"), digest_size=4).digest(), "big") % _VECTOR_DIM
                token_counts[slot] = token_counts.get(slot, 0) + 1
        for slot, count in token_counts.items():
            # sublinear term frequency reduces the effect of repeated tokens.
            vector[slot] = 1.0 + math.log(count)
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def name(self) -> str:
        return "no_cost_deterministic_ngram"

    def get_config(self) -> dict[str, Any]:
        return {"dim": _VECTOR_DIM, "ngram_sizes": list(_NGRAM_SIZES)}

    @classmethod
    def build_from_config(cls, config: dict[str, Any]) -> "DeterministicEmbedding":
        return cls()

    @staticmethod
    def validate_config(config: dict[str, Any]) -> None:
        return None

    def is_legacy(self) -> bool:
        # Fully implements the modern config protocol, so not a legacy function.
        return False

    def default_space(self) -> str:
        # Chroma serializes the embedding config and reads this for the
        # collection's distance space; cosine matches normalized vectors.
        return "cosine"

    def supported_spaces(self) -> list[str]:
        # Vectors are L2-normalized, so cosine is the natural distance space.
        return ["cosine"]
