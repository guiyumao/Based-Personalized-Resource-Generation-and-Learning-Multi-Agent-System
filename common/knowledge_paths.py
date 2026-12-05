"""Resolve the existing corpus with an optional isolated runtime root."""

import hashlib
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from common.config import Settings

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE_ROOT = Path(os.getenv("KNOWLEDGE_RUNTIME_ROOT", str(PROJECT_ROOT))).resolve()
CORPUS_DIR = KNOWLEDGE_ROOT / "knowledge_base" / "corpus"

# Retain the original reference for review, but exclude its incorrect Ping
# explanation from indexing and student retrieval. RFC 792 defines ICMP Echo.
EXCLUDED_CORPUS_SOURCES = frozenset({"computer_networks/source_8f70633af4c974d8.md"})


def is_excluded_corpus_source(source: str) -> bool:
    normalized = source.replace("\\", "/").removeprefix("knowledge_base/corpus/")
    return normalized in EXCLUDED_CORPUS_SOURCES


def index_manifest_path(settings: "Settings") -> Path:
    if settings.chroma_mode == "persistent":
        return Path(settings.chroma_persist_directory) / "index_manifest.json"
    if settings.chroma_mode == "postgres":
        # In Compose, APIs and workers share knowledge_base, while /app/.cache
        # belongs to each container. Keep the PostgreSQL namespace separate too.
        namespace = json.dumps([settings.chroma_collection_name, settings.chroma_collection_version])
        key = hashlib.sha256(namespace.encode("utf-8")).hexdigest()
        return KNOWLEDGE_ROOT / "knowledge_base" / "index" / f"pgvector-{key}.json"
    return KNOWLEDGE_ROOT / ".cache" / f"chroma-index-{settings.chroma_collection_name}.json"
