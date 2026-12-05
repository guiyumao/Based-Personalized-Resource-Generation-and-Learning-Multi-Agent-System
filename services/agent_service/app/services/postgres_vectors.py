"""PostgreSQL implementation of the vector operations used by RAG."""

import json
from collections.abc import Sequence

from sqlalchemy import text

from common.db.session import engine


FIELDS = {
    "documents": "document",
    "metadatas": "metadata",
    "embeddings": "CAST(embedding AS text)",
}
DEFAULT_FIELDS = ("documents", "metadatas")


def _metadata_filter(where):
    if not where:
        return None
    if set(where) == {"$and"}:
        combined = {}
        for item in where["$and"]:
            child = _metadata_filter(item)
            if child is None:
                raise ValueError("Empty metadata condition")
            for key, value in child.items():
                if key in combined and combined[key] != value:
                    raise ValueError("Conflicting metadata conditions")
                combined[key] = value
        return combined
    result = {}
    for key, value in where.items():
        if key.startswith("$"):
            raise ValueError("Unsupported metadata filter")
        if isinstance(value, dict) and set(value) == {"$eq"}:
            value = value["$eq"]
        if not isinstance(value, (str, bool, int, float)):
            raise ValueError("Expected a scalar metadata filter")
        result[key] = value
    return result


def _vector(value):
    values = [float(item) for item in value]
    if len(values) != 384:
        raise ValueError("Expected a 384-dimensional MiniLM vector")
    return json.dumps(values, allow_nan=False)


class PostgresVectorCollection:
    """Scope independently by configured collection name and version."""

    def __init__(self, name, version, embedding_function):
        if engine.dialect.name != "postgresql":
            raise RuntimeError("CHROMA_MODE=postgres requires a PostgreSQL application database")
        self.name = name
        self.version = version
        self.embedding_function = embedding_function
        self.metadata = {"collection_version": version}

    def _scope(self, ids=None, where=None):
        clause = "collection = :collection AND version = :version"
        params = {"collection": self.name, "version": self.version}
        if ids is not None:
            clause += " AND id = ANY (CAST(:ids AS text[]))"
            params["ids"] = list(ids)
        filters = _metadata_filter(where)
        if filters:
            clause += " AND metadata @> CAST(:filters AS jsonb)"
            params["filters"] = json.dumps(filters, allow_nan=False)
        return clause, params

    def count(self):
        clause, params = self._scope()
        with engine.connect() as conn:
            return conn.execute(text(f"SELECT count(*) FROM rag_vectors WHERE {clause}"), params).scalar_one()

    def upsert(self, *, ids, documents, metadatas=None, embeddings=None):
        if embeddings is None:
            embeddings = self.embedding_function(documents)
        with engine.begin() as conn:
            self.write_batch(conn, ids=ids, documents=documents, metadatas=metadatas, embeddings=embeddings)

    def write_batch(self, conn, *, ids, documents, metadatas, embeddings):
        """Write a batch on the caller's transaction for offline index transfer."""
        if metadatas is None:
            metadatas = [{} for _ in ids]
        records = [
            dict(collection=self.name, version=self.version, id=doc_id, document=document,
                 metadata=json.dumps(metadata or {}, allow_nan=False), embedding=_vector(vector))
            for doc_id, document, metadata, vector in zip(ids, documents, metadatas, embeddings, strict=True)
        ]
        if records:
            conn.execute(text("""
                INSERT INTO rag_vectors (collection, version, id, document, metadata, embedding)
                VALUES (:collection, :version, :id, :document, CAST(:metadata AS jsonb), CAST(:embedding AS vector))
                ON CONFLICT (collection, version, id) DO UPDATE SET
                  document = EXCLUDED.document,
                  metadata = EXCLUDED.metadata,
                  embedding = EXCLUDED.embedding
            """), records)

    def delete(self, *, ids=None, where=None):
        if ids is None and not where:
            raise ValueError("Vector deletion requires IDs or a metadata condition")
        clause, params = self._scope(ids, where)
        with engine.begin() as conn:
            conn.execute(text(f"DELETE FROM rag_vectors WHERE {clause}"), params)

    def get(self, *, ids=None, where=None, include: Sequence[str] = DEFAULT_FIELDS, limit=None, offset=0):
        fields = ["id", *(FIELDS[key] for key in include)]
        clause, params = self._scope(ids, where)
        with engine.connect() as conn:
            rows = conn.execute(text(f"""
                SELECT {", ".join(fields)} FROM rag_vectors WHERE {clause}
                ORDER BY id LIMIT :limit OFFSET :offset
            """), dict(params, limit=limit, offset=offset)).all()
        return self._pack(rows, include)

    def query(self, *, query_texts=None, query_embeddings=None, where=None, n_results=10,
              include: Sequence[str] = (*DEFAULT_FIELDS, "distances")):
        if query_embeddings is None:
            query_embeddings = self.embedding_function(query_texts)
        # Chroma's default L2 score is squared Euclidean distance.
        distance = "embedding <-> CAST(:vector AS vector)"
        fields = ["id", *(f"power({distance}, 2)" if key == "distances" else FIELDS[key] for key in include)]
        clause, params = self._scope(where=where)
        result = {key: [] for key in ("ids", *include)}
        with engine.connect() as conn:
            for vector in query_embeddings:
                rows = conn.execute(text(f"""
                    SELECT {", ".join(fields)} FROM rag_vectors WHERE {clause}
                    ORDER BY {distance}, id LIMIT :limit
                """), dict(params, vector=_vector(vector), limit=n_results)).all()
                for key, values in self._pack(rows, include).items():
                    result[key].append(values)
        return result

    @staticmethod
    def _pack(rows, fields):
        result = {"ids": [row[0] for row in rows]}
        for index, field in enumerate(fields, 1):
            result[field] = [json.loads(row[index]) if field == "embeddings" else row[index] for row in rows]
        return result
