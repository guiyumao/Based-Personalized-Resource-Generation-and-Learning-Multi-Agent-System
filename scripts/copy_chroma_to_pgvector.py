"""Copy one stopped-for-writes Chroma collection into an empty PostgreSQL namespace."""

import argparse

import chromadb
from sqlalchemy import text

from common.config import get_settings
from common.db.session import engine
from services.agent_service.app.services.postgres_vectors import PostgresVectorCollection


def copy_collection(source, target, batch_size):
    expected = source.count()
    if expected == 0:
        raise ValueError("Source collection is empty; initialize a fresh index instead")
    metric = (source.configuration_json.get("hnsw_configuration") or {}).get("space")
    if metric != "l2" or (source.metadata or {}).get("hnsw:space", "l2") != "l2":
        raise ValueError("Source index must use L2 distance")

    scope = {"collection": target.name, "version": target.version}
    count = text("SELECT count(*) FROM rag_vectors WHERE collection = :collection AND version = :version")
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:collection), hashtext(:version))"), scope)
        if conn.execute(count, scope).scalar_one():
            raise ValueError("Destination collection and version must be empty")
        offset = 0
        while offset < expected:
            page = source.get(
                limit=batch_size, offset=offset,
                include=["documents", "metadatas", "embeddings"],
            )
            ids = page["ids"]
            if not ids:
                raise ValueError("Source changed during index copy")
            target.write_batch(
                conn, ids=ids, documents=page["documents"],
                metadatas=page["metadatas"], embeddings=page["embeddings"],
            )
            offset += len(ids)
        if offset != expected or source.count() != expected or conn.execute(count, scope).scalar_one() != expected:
            raise ValueError("Index count changed during copy; transaction rolled back")
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-host", required=True)
    parser.add_argument("--source-port", type=int, default=8000)
    parser.add_argument("--batch-size", type=int, default=500)
    args = parser.parse_args()
    if not 1 <= args.batch_size <= 1000:
        parser.error("--batch-size must be 1–1000")
    settings = get_settings()
    if settings.chroma_mode != "postgres":
        parser.error("Set CHROMA_MODE=postgres and select the destination PostgreSQL database")
    client = chromadb.HttpClient(host=args.source_host, port=args.source_port)
    source = client.get_collection(settings.chroma_collection_name, embedding_function=None)
    target = PostgresVectorCollection(settings.chroma_collection_name, settings.chroma_collection_version, None)
    print(f"Copied {copy_collection(source, target, args.batch_size)} indexed records")


if __name__ == "__main__":
    main()
