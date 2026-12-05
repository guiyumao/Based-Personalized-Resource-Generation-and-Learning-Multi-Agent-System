# PostgreSQL vector candidate rehearsal

The PostgreSQL image was built from the existing PostgreSQL 16 base and the pinned pgvector 0.8.7 package. Its local image ID is `sha256:4b74132d5a8a11909dceeed5bb48589872d425b8280537da31151a65ee3f4aa8`. The first runtime rehearsal used the MiniLM backend image with read-only source mounts.

- A disposable PostgreSQL instance, with no Chroma container, passed the real MiniLM smoke probe. This exercised 384-dimensional indexing, English and Chinese fixture queries, subject filters, draft access controls and deletion.
- A separate transfer fixture copied five Chroma records in batches of two. Documents and metadata matched, and every vector matched within absolute tolerance `1e-7`. A repeat copy rejected a populated destination. A deliberately invalid second page rolled back the first page. Filtered and owner queries passed and a deletion in PostgreSQL left the original Chroma data intact.
- A custom-format PostgreSQL dump restored into a separate database on the same isolated server, preserving pgvector 0.8.7 and four 384-dimensional records.
- The full candidate Compose stack started without Chroma. Clean migration, admin initialization, all six API health checks, attachment access control, homework flow and real text retrieval passed. The RAG and knowledge regression suites passed 32 tests.

This establishes a local candidate compatible with the project's default squared L2 index. A production corpus transfer, publication workflow acceptance, scale and latency measurements, and scans of the exact images remain pending.

## Packaged backend build

The complete backend rebuilt as `sha256:5174161f91ae18eb3d98e7029ed88f8f5ae034f95235e253c9731ac4316f9c64`, including the PostgreSQL adapter, importer, and checked MiniLM assets. Fresh migration, administrator bootstrap and vector initialization ran from this image without source mounts. Docker Desktop initially returned HTTP 500 near disk exhaustion. After clearing regenerable caches and restarting the WSL VM, the engine and five existing development services passed their connectivity checks. The disposable candidate project needed fresh RabbitMQ and Neo4j volumes after its initial-startup files were corrupted. Its PostgreSQL volume remained readable.

The packaged stack passed the six API and classroom smoke, real MiniLM retrieval, and knowledge publication and withdrawal without Chroma or source mounts. Publication was verified through the administrator API and the actual Worker. Retrying the request returned the original task, and withdrawal marked the database version inactive, removed the corresponding vectors and made them absent from public retrieval. The input was an original synthetic fixture, with its completed fetch record seeded in the isolated database.

After replacing PostgreSQL's privilege-drop utility with `setpriv`, the candidate stack passed the classroom smoke again, Neo4j returned a Cypher result, and MiniLM retrieval passed in a new index namespace. The previous namespace retained 192 indexed rows after the publication reconciliation. See [runtime scan results](image-scan.md). Production corpus performance and deployment-host acceptance remain pending.
