"""Verify baked MiniLM indexing and retrieval in a disposable stack."""
import numpy as np

from services.agent_service.app.services.rag import ChromaRetriever


retriever = ChromaRetriever()
ids = ["tcp", "bread", "private", "cn"]
documents = [
    "TCP retransmits packets when no acknowledgement arrives before the timeout.",
    "Bread dough rises as yeast ferments sugar and releases carbon dioxide.",
    "TCP retransmission follows the absence of an acknowledgement before timeout.",
    "二叉搜索树的左子树键值小于根节点，右子树键值大于根节点。",
]
metadata = [
    {"subject": "networks", "source": "release-smoke"},
    {"subject": "cooking", "source": "release-smoke"},
    {"subject": "networks", "scope": "personal_draft", "owner_user_id": "17"},
    {"subject": "数据结构", "source": "release-smoke"},
]
assert retriever.collection.count() == 0, "Use a fresh isolated collection"
retriever.upsert_documents(ids, documents, metadata)
stored = retriever.collection.get(ids=ids, include=["embeddings"])
vectors = np.asarray(stored["embeddings"])
assert vectors.shape == (len(ids), 384)
assert np.isfinite(vectors).all()
assert not np.allclose(vectors[0], vectors[1])

query = "How does TCP recover when a packet acknowledgement does not arrive?"
public = retriever.retrieve_with_metadata(query, 4, retrieval_mode="vector")
assert public[0]["id"] == "tcp"
assert {row["id"] for row in public} == {"tcp", "bread", "cn"}
filtered = retriever.retrieve_with_metadata(
    query, 2, filters={"subject": "networks"}, retrieval_mode="vector",
)
assert [row["id"] for row in filtered] == ["tcp"]
assert [row["id"] for row in retriever.retrieve_personal(17, query)] == ["private"]
assert retriever.retrieve_personal(18, query) == []
chinese = retriever.retrieve_with_metadata(
    "二叉搜索树的左子树键值如何比较？", 1, filters={"subject": "数据结构"},
    retrieval_mode="vector",
)
assert [row["id"] for row in chinese] == ["cn"]
retriever.delete_documents(ids)
assert retriever.collection.count() == 0
print("PASS real 384-dimensional MiniLM vectors, text ranking, metadata and private visibility")

