# Computer networking corpus retrieval rehearsal

An isolated PostgreSQL 16.16 database used a memory-only data volume. The existing packaged MiniLM backend ran the changed indexing and retrieval modules from read-only source mounts. The corpus came from that packaged image. External model calls and generated tags were disabled.

- Indexed 32 packaged Markdown files into 197 pgvector records. A second process saw the shared manifest and skipped all 32 unchanged files. The manifest now lives in the shared knowledge volume, with a distinct namespace for each PostgreSQL collection name and version.
- On six manually labelled queries in Chinese and English, hybrid and vector retrieval each found the expected source in the first five results for five queries. In both modes, one query returned zero visible results because unpublished rows consumed the retrieval window.
- After adding a bounded follow-up search and filtering its results through the same visibility gate, both modes found an expected source within the first five results for all six queries. Hybrid ranked an expected source first on all six. Vector ranked one first on five and fifth on one. The local samples have per-query timings in the JSON evidence and do not measure production latency.
- The external UDP reference `computer_networks/source_8f70633af4c974d8.md` incorrectly describes standard Ping as UDP. It is excluded from indexing and student retrieval. Before reindexing, the visibility gate hid its four old records. Incremental reindexing removed those records and left 31 manifest documents and 193 indexed chunks. The source file is retained for review. [RFC 792](https://www.rfc-editor.org/rfc/rfc792)

[Before](corpus-retrieval-before.json) · [After](corpus-retrieval-after.json) · [Index build](corpus-index.log) · [Incremental fix](corpus-reindex.log)

The labelled target is a source file, so a hit does not establish answer correctness or coverage across courses. RAG, knowledge publication and document regression suites passed 34 tests.

## Packaged confirmation

The rebuilt backend image `sha256:81042d3edd70414952c75c49c09405f4b281c6f3c0d26b0637486c49f03e5393` started in the full pgvector Compose stack against PostgreSQL 16.16 without source mounts. It passed the six API and classroom smoke checks. The Agent container indexed 31 eligible files into 193 records. The separate assistant Worker container read the same manifest and matched all 12 combinations of query and retrieval mode. See [build log](corpus-backend-build.log), [index log](corpus-index-packaged.log) and [packaged queries](corpus-retrieval-packaged.json).
