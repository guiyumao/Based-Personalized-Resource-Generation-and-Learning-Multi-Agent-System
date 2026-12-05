# Default production vector topology

`release.py` now selects the PostgreSQL/pgvector overlay for check, migration, administrator bootstrap and startup. The application containers use a separate database role. The old `--vector-postgres` option remains valid. `--legacy-chroma` explicitly selects the legacy Compose topology and requires its own image digest.

- The release preflight passed against real Docker Compose with the default template and no Chroma image configured. It accepted an explicit, digest-pinned legacy configuration and rejected the legacy mode without a Chroma image. It also verified database role separation and credential redaction.
- The invocation `release.py up` exited before deploying when an isolated, stopped legacy Chroma container carried the selected project's Compose labels. The test container held no application data and was removed afterward.
- Two isolated projects used the same default manifest selection function as `release.py`, with local candidate image tags and a loopback ingress. PostgreSQL/pgvector initialized successfully and neither project contained a Chroma server, gateway, or initializer. The six APIs, homework and attachment access, Worker publication and withdrawal, trusted local HTTPS and HTTP/2 passed. Snapshot recovery preserved the attachment hash and access, filtered vector retrieval, migration `20261022_0042`, four test accounts and 189 vector records.

Registry delivery, public ACME and target-host recovery remain outside this local rehearsal. SakuraFrp uses its own deployment and data.
