# PostgreSQL and file snapshot recovery

The rehearsal used separate source and destination Compose projects on the same Docker host. Each project had its own PostgreSQL container and named file volumes. The tested backend image was `sha256:fbf5b7c4ff961ab62ee96cf44118ee90be7ea076eb48be34b1bfb7abf9d408ea`.

- Seeded a classroom assignment through the APIs, including student submission, original attachment and teacher review. Seeded one Chroma document with an explicit vector and metadata, plus file markers in corpus, resources and application storage.
- Stopped the source stack, started only PostgreSQL, and generated a snapshot with the operator helper. The SHA-256 manifest covered the 290,895-byte database dump and 527,681-byte file archive.
- Restored into a fresh project before application startup. Both checksums passed. The stack started with restored accounts, and student and teacher downloads matched the original attachment hash. An unrelated student received 403 and anonymous access received 401.
- The restored vector matched the metadata-filtered query, and all three file markers matched. A second restore into the populated database was rejected. A deliberately incorrect checksum was also rejected before restore.

This exercise covered the base stack's PostgreSQL and five application volumes. It used local snapshots and loopback HTTP. Off-host transfer and restore, Neo4j, Caddy state and the rebuilt Chroma override's alternate volume remain outside this rehearsal.
