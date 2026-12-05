# PostgreSQL 16.16 minor upgrade and vector query rehearsal

Rebuilt database image ID `sha256:51855cd1338fe3ac61873b59f85ccd3b9c9f3d143a4b91def820ab02e3bef589`. The pinned PostgreSQL 16.16 base contains APT 3.0.4, and the image adds pgvector 0.8.7 and Debian's patched zlib package. [PostgreSQL 16.16 release notes](https://www.postgresql.org/docs/release/16.16/) · [Debian APT advisory](https://security-tracker.debian.org/tracker/CVE-2026-109518) · [Debian zlib advisory](https://security-tracker.debian.org/tracker/CVE-2026-85091)

A fresh isolated PostgreSQL 16.15 instance loaded the application schema through Alembic head `20261022_0042` and wrote 20,000 synthetic 384-dimensional vectors. It stopped cleanly, and 16.16 opened the same named data volume. SQL confirmed the migration head, pgvector version, row count and vector dimension. The PostgreSQL process used a nonzero UID. The project development database was outside the rehearsal.

The packaged backend queried through its PostgreSQL vector adapter and verified the expected first result for every sample. These local p95 measurements exclude embedding inference and HTTP. The host workload was uncontrolled, so the results do not isolate a PostgreSQL version effect.

| Query | Concurrency | 16.15 p95 | 16.16 p95 after scanner exit |
| --- | ---: | ---: | ---: |
| One subject, 1,000 matching rows | 1 | 3.96 ms | 6.51 ms |
| One subject, 1,000 matching rows | 8 | 15.30 ms | 22.05 ms |
| All 20,000 rows | 1 | 12.46 ms | 19.20 ms |
| All 20,000 rows | 8 | 15.36 ms | 25.61 ms |

See [benchmark probe](vector-latency.py), [before](before.json), [concurrent with scanner](after.json), and [after scanner exit](after-quiet.json). Each row contains 160 queries. Target-host load, representative course queries, generation latency and production data migration remain unverified. For an existing deployment, review PostgreSQL's index-specific upgrade instructions before cutover.
