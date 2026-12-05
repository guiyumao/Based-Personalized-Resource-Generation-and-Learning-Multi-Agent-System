import sys

from services.agent_service.app.services.rag import ChromaRetriever

mode = sys.argv[1]
collection = ChromaRetriever().collection
rows = 1100
if mode == "seed":
    assert collection.count() == 0
    collection.upsert(
        ids=[f"source-{i}" for i in range(rows)],
        documents=[f"document {i}" for i in range(rows)],
        metadatas=[{"group": i % 2} for i in range(rows)],
        embeddings=[[1.0, i / rows, 0.0] for i in range(rows)],
    )

original = collection.get(ids=["source-1077"], include=["documents", "metadatas", "embeddings"])
assert original["documents"] == ["document 1077"]
assert original["metadatas"] == [{"group": 1}]
assert abs(original["embeddings"][0][1] - 1077 / rows) < 1e-6
assert collection.query(
    query_embeddings=[[1.0, 1077 / rows, 0.0]], n_results=1, where={"group": 1}
)["ids"] == [["source-1077"]]
assert collection.count() == rows
if mode == "target":
    collection.upsert(ids=["target-only"], documents=["target"], embeddings=[[0., 0., 1.]])
    assert collection.count() == rows + 1
print(f"PASS {mode}: count, stored vector, metadata, document and filtered nearest neighbor")
