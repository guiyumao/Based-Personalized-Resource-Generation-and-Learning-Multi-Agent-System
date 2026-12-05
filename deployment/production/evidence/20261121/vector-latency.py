"""Run against the isolated 20,000-row vector fixture used for the minor upgrade."""
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from time import perf_counter

from services.agent_service.app.services.rag import ChromaRetriever


collection = ChromaRetriever().collection
assert collection.count() == 20000
samples = [(i * 499) % 20000 for i in range(160)]
vectors = {i: [math.sin((i + 1) * j) / 12.0 for j in range(1, 385)] for i in samples}


def query(index, filtered):
    expected = samples[index]
    where = {"subject": f"subject_{expected % 20}"} if filtered else None
    start = perf_counter()
    result = collection.query(query_embeddings=[vectors[expected]], where=where, n_results=5, include=[])
    elapsed = (perf_counter() - start) * 1000
    assert result["ids"][0][0] == str(expected), (expected, result["ids"])
    return elapsed


def measure(filtered, workers):
    for index in range(8):
        query(index, filtered)
    start = perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        elapsed = sorted(pool.map(lambda index: query(index, filtered), range(len(samples))))
    return {
        "filter": "1,000 rows per subject" if filtered else "none",
        "concurrency": workers,
        "queries": len(elapsed),
        "p50_ms": round(median(elapsed), 2),
        "p95_ms": round(elapsed[math.ceil(len(elapsed) * 0.95) - 1], 2),
        "qps": round(len(elapsed) / (perf_counter() - start), 1),
    }


print(json.dumps({"phase": sys.argv[1], "rows": 20000, "measurements": [
    measure(filtered, workers) for filtered in (True, False) for workers in (1, 8)
]}, ensure_ascii=True))

