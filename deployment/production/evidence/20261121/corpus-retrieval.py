"""Read-only pgvector retrieval probe for the packaged computer networking corpus."""
import json
from pathlib import Path
from time import perf_counter

from common.config import get_settings
from common.knowledge_paths import index_manifest_path
from services.agent_service.app.services.knowledge_base_admin import _read_manifest
from services.agent_service.app.services.rag import ChromaRetriever, _manifest_revision


settings = get_settings()
store = ChromaRetriever()
manifest = index_manifest_path(settings)
assert manifest.parent == Path("/app/knowledge_base/index")
assert len(_read_manifest()["documents"]) == 31
assert _manifest_revision(settings)
assert store.collection.count() == 193

cases = [
    ("zh", "为什么 TCP 建立连接需要三次握手？", {"source_1a30c471b829679c.md"}),
    ("zh", "传输层的多路复用和多路分解", {"source_b6f8b4a93992e214.md"}),
    ("zh", "TCP 和 UDP 的区别是什么？", {
        "source_1a30c471b829679c.md", "source_b6f8b4a93992e214.md",
    }),
    ("en", "Princeton COS 461 syllabus and lecture schedule", {"Princeton计算机网络课程.md"}),
    ("en", "Stanford CS144 lab assignment grading and course information", {"Stanford计算机网络.md"}),
    ("en", "Why does TCP require a three-way handshake?", {"source_1a30c471b829679c.md"}),
]
observations = []
for mode in ("hybrid", "vector"):
    for language, query, expected in cases:
        start = perf_counter()
        rows = store.retrieve_with_metadata(
            query, 5, filters={"subject": "computer_networks"}, retrieval_mode=mode,
        )
        sources = [Path(row["metadata"]["source"]).name for row in rows]
        assert all(not source.startswith("candidate_") and source != "source_8f70633af4c974d8.md" for source in sources)
        matched = next((i for i, source in enumerate(sources, 1) if source in expected), None)
        observations.append({
            "mode": mode, "language": language, "query": query, "expected": sorted(expected),
            "returned_sources": sources, "expected_rank": matched,
            "elapsed_ms": round((perf_counter() - start) * 1000, 2),
        })
print(json.dumps({"documents": 31, "chunks": 193, "observations": observations}, ensure_ascii=True))


