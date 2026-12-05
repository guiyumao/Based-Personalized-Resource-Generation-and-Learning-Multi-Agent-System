# Single-host production deployment

This is a production-oriented Docker Compose target for one Linux amd64 host with a public DNS name. Use `release.py` for the default PostgreSQL/pgvector topology. The standalone `compose.yml` is the base manifest and also defines the legacy Chroma topology.

## Current release gates

Do not expose this stack to real learners until every item below has evidence for the selected host and release:

- Build and scan the exact backend, frontend, PostgreSQL/pgvector and RabbitMQ images. Scan the pinned Redis and Neo4j middleware images used by the target release as well.
- Provision a Linux host, point the domain at it, allow inbound TCP 80/443 and UDP 443, and set the real domain and ACME contact.
- Provide a supported PostgreSQL backup destination outside this host and complete a restore drill. Named Docker volumes alone are not backups or high availability.
- Exercise the full Alembic migration chain against a clean PostgreSQL database and a copy of the intended release database. Resolve any dialect or data-migration failures before cutover.
- Confirm the operational admin bootstrap, rotate all credentials, configure a model provider and budget if AI generation is enabled, and complete role-based business smoke tests.
- Decide incident ownership, alert delivery, retention, privacy, and recovery objectives. This Compose file does not provide multi-host redundancy, off-site backup, or an alerting service.

Local verification as of 2026-11-21:

- The current Linux amd64 frontend and backend images passed isolated pgvector Compose startup, clean migration to `0044`, administrator bootstrap, six proxied API health checks, and the teacher/student homework and attachment workflow. Docker Scout reported zero critical findings, one high finding for the frontend and 15 high findings from the backend SPDX inventory. Review the remaining findings against the deployment configuration. [Current image digests and rehearsal](evidence/20261121/current-0044.md)
- The default release topology passed an isolated end-to-end rehearsal and snapshot restore with pgvector and zero Chroma containers. The release guard blocked a switch over a project that still had a legacy Chroma container. [Default topology evidence](evidence/20261121/pgvector-default.md)
- An isolated Compose project bound to loopback HTTP ran the clean PostgreSQL migration, administrator bootstrap, all six APIs, and both workers. The final image build fixed Caddy's SPA fallback rewriting API requests and made a new homework volume writable by the application user. Through Caddy, the smoke test covered SPA deep links, six API health routes, administrator login, agent JWT enforcement, blocked API documentation, and the teacher/student homework flow through review. The student and teacher could download the original attachment; an unrelated account received 403 and an anonymous request received 401.
- An isolated snapshot rehearsal restored PostgreSQL and five application volumes to a second Compose project. The restored attachment matched the source hash and retained role restrictions. Corpus, resources, storage and a filtered Chroma query also passed. See [snapshot recovery evidence](evidence/20261121/snapshot-recovery.md). A separate recovery host still requires verification.
- Docker Scout scanned the rebuilt backend, frontend and standalone Chroma candidates. The latest backend has 14 high findings, the rebuilt frontend has 1 high finding, and the standalone Chroma candidate has 1 critical and 6 high findings. See [image IDs and scan results](evidence/20261121/image-scan.md).
- The rebuilt frontend image also passed local CA verification, HTTP/2 negotiation and Zstandard asset serving in two disposable pgvector stacks. The homework workflow, knowledge publication and withdrawal, and snapshot recovery passed with that exact image. [Ingress build and rehearsal evidence](evidence/20261121/ingress-patched.md)
- The patched RabbitMQ 4.4.1 image passed broker redelivery and restart durability, Worker interruption recovery, the pgvector business flow and local snapshot recovery. Its image scan reports no critical advisories and one high finding in musl. [Broker build and rehearsal evidence](evidence/20261121/rabbitmq-4.4.1.md)
- An isolated full-stack rerun with the vector gateway passed clean migration, administrator login, six API health checks and the homework flow through review. The application opened the provisioned collection and completed vector upsert, lookup, filtered query and deletion through the gateway. Raw Chroma DNS and direct TCP access were unavailable from the application network. See [gateway verification](evidence/20261121/chroma-gateway.md).
- An isolated copy of 1,100 indexed records preserved vectors, documents and filtered results when switching to the rebuilt Chroma image. Rollback reopened the original volume, and the full stack passed its homework smoke test with the rebuilt image. See [copy and rollback rehearsal](evidence/20261121/chroma-copy.md).

- Frontend: 73 tests and Vite build passed; npm audit reported 0.
- Backend: after removing python-jose and using the existing HMAC JWT implementation, 53 authentication tests passed. The earlier Bookworm and first Trixie images are historical candidates; the scan report above refers to the rebuilt image used for the Compose smoke test.
- Legacy Chroma: the official compatibility image has 13 critical and 103 high Docker Scout findings (`evidence/20261120/chroma-063-scout.sarif`). The standalone Trixie build passed dependency checks and vector operations and still carries a critical finding in the `chromadb` package. The default release topology excludes both legacy server builds.
- The backend bundles MiniLM and passed offline indexing and retrieval through Chroma. The later packaged pgvector backend passed six course-content source checks in two retrieval modes. Its exact image scan reported zero critical and 14 high findings. See [MiniLM verification](evidence/20261121/minilm.md) and [packaged corpus verification](evidence/20261121/corpus-retrieval.md).
- Alembic 1.20.1 reached `20261121_0044` on clean PostgreSQL 16.15 and upgraded a database with synthetic users at `0042`. The rehearsal verified defaults, cascading deletes, downgrade and re-upgrade. The head check rejected an empty database and one at `0042`, and accepted `0044`. A custom-format dump restored the head, a user, an academic profile and a synthetic academic account binding to a separate database in the same instance. Rehearse the cutover using the selected container image and a copy of the intended release database.

The Linux Compose release awaits a target host, DNS, and runtime credentials. Public HTTPS for that release, target-host recovery, and real model quality still require verification. The repository also records a separate SakuraFrp deployment with its own runtime. [Project status](../../DEV_STATE.md)


## Prepare secrets

Use `prepare_env.py` to prepare a new file from the template with generated credentials. Supply the real hostname, contact, reviewed release identifier and image digests. The tool refuses to write incomplete configurations and will never replace an existing file. Add `--legacy-chroma` with both Redis and Chroma digests for that topology. Run `release.py check` on the prepared file before publishing. On Windows, keep the prepared file in a directory with restricted ACLs until it is transferred to its Linux host.

Copy `deployment/production/.env.example` to repository-root `.env.production`. Restrict it to the deployment operator (`chmod 600 .env.production`), replace every placeholder, and pin all images to approved digests. Generate URL-safe database/queue passwords and a separate JWT secret. Do not commit `.env.production`.

Use a release identifier derived from the reviewed source revision:

```sh
docker compose --env-file .env.production -f deployment/production/compose.yml \
  -f deployment/production/compose.pgvector.yml --profile build build backend-image frontend
docker build --platform linux/amd64 -f deployment/production/Dockerfile.postgres-vector -t PERSONALIZED_POSTGRES_IMAGE .
docker build -f deployment/production/Dockerfile.rabbitmq -t PERSONALIZED_RABBITMQ_IMAGE .
```

The backend build fetches the pinned MiniLM ONNX archive and validates its SHA-256 before extraction. The deployed container uses the bundled model. If the build system uses a staged local archive, place the exact `onnx.tar.gz` in a separate directory and pass it as the `minilm-archive` build context. The checksum and network-disabled inference check are the same on either path.

```sh
docker build --build-context minilm-archive=/path/to/model-archive-directory \
  -f Dockerfile.backend -t PERSONALIZED_BACKEND_IMAGE .
```

For registry deployment, push the reviewed images and set `BACKEND_IMAGE`, `FRONTEND_IMAGE`, `POSTGRES_IMAGE` and `RABBITMQ_IMAGE` to their registry digest references before continuing. Set separate `POSTGRES_APP_USER` and `POSTGRES_APP_PASSWORD` values for the application role.

Run the release guard on the deployment host. It checks the settings resolved by Docker Compose, including overrides from the environment, and keeps the resolved credentials out of its diagnostic output. It requires digest references, non-placeholder host and contact values, and distinct deployment secrets. A successful check covers configuration only. Verify that the pinned images are available and approved for release before running deployment commands.

```sh
python3 deployment/production/release.py check
```

## First deployment and upgrades

Back up any existing database before changing the release. The migration service starts PostgreSQL and applies migrations explicitly. The application containers have `AUTO_CREATE_SCHEMA=false`. Before starting the application or creating the first administrator, the release guard runs a read-only Alembic check from the selected backend image. Both commands stop if the database is unreachable or its revision differs from the image. For a rollback to an image with a different schema head, restore the matching snapshot before starting that image.

```sh
python3 deployment/production/release.py migrate
# First deployment only:
python3 deployment/production/release.py admin-bootstrap
python3 deployment/production/release.py up
```

`admin-bootstrap` creates the first administrator. Re-running it preserves the credentials and profile of an existing administrator; a username owned by a non-administrator is rejected without changing its role. After the first administrator is created and rotated through the UI, remove `DEFAULT_ADMIN_PASSWORD` from the persistent `.env.production`; `AUTO_CREATE_ADMIN=false` prevents application restarts from resetting that account.

The Python image installs the hash-pinned runtime set from `requirements.lock`; regenerate it from `pyproject.toml` and `requirements.in` with the Linux target command recorded in the lock header when dependencies change, then review the resulting security audit. The frontend lock resolves package tarballs from the official npm registry and the Docker build verifies the full tree with `npm ci`.

The frontend image builds Caddy with the pinned Go builder and the dependency versions in `Dockerfile.frontend`. Its runtime contains the static Caddy binary, the CA bundle, the Caddyfile and the Vue site. Use `caddy version`, `caddy build-info` or `caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile` as direct container commands for deployment checks.

The frontend and six APIs are published through Caddy only. Caddy obtains HTTPS certificates for `DOMAIN`; backend ports, PostgreSQL, Redis, RabbitMQ, Chroma and Neo4j are not bound to the host. API paths match the Vue app's same-origin `/api/user`, `/api/agent`, `/api/resource`, `/api/evaluation`, `/api/teacher`, and `/api/system` endpoints. Agent API requests pass a JWT check through the user service; only the agent liveness endpoint is public. The durable assistant and path workers run as separate processes.

The path Worker records a PostgreSQL heartbeat every five seconds. On restart, the sweep ends abandoned runs after the 45-second stale threshold and continues queued work. Interrupted path runs report `FAILED / WORKER_INTERRUPTED` because model calls or writes may already have occurred. The assistant Worker can replay eligible read-only jobs; jobs with possible side effects follow their existing interruption policy.

The environment sample expects the patched RabbitMQ 4.4.1 Alpine image for a fresh broker. Its Dockerfile pins the upstream image and updates OpenSSL and zlib from Alpine's stable repository. For an existing 3.13 deployment, preserve the broker data and account for every queue before cutover. Rehearse a separate broker migration or follow the upstream upgrade path through 4.2.x with the required stable feature flags enabled. The application snapshot excludes broker data, and the PostgreSQL sweep covers database-backed tasks. [RabbitMQ upgrade documentation](https://www.rabbitmq.com/docs/upgrade)

The default vector initializer creates the pgvector schema and grants application access before the six APIs and two workers start. Keep `scripts/bootstrap_pgvector.py` with the reviewed deployment files for its read-only mount. The legacy topology starts `chroma-bootstrap` and an internal `chroma-gateway` to serve the configured collection during migration or compatibility rehearsals.

Before inviting users, verify `https://$DOMAIN/health`, all six API health endpoints through a protected operator smoke check, admin login, a teacher-to-student class/homework flow, attachment download authorization, and worker task recovery. Do not use the public FastAPI docs endpoints; the proxy blocks them.

## Backup and rollback

The restore helper requires the original two-file checksum manifest and reads the PostgreSQL dump and compressed file indexes before starting a restore. If a database or volume check fails, the restore stops before writing to the destination.

### PostgreSQL and application files

The snapshot helper backs up PostgreSQL, including the pgvector index, plus homework originals, the knowledge corpus, generated resources and application storage. It also archives the legacy Chroma volume for compatibility. Set `BACKUP_DIRECTORY` in the env file to an absolute, restricted, writable host directory. Use a fresh directory for each snapshot. The helper writes a database dump and file archive in one `snapshot` subdirectory and records their SHA-256 checksums.

Stop application services and workers before the copy, and keep any external writers paused. Start PostgreSQL alone for the dump.

```sh
set -- docker compose --env-file .env.production -f deployment/production/compose.yml -f deployment/production/compose.pgvector.yml
"$@" stop
"$@" up -d --wait postgres
"$@" -f deployment/production/compose.backup.yml run --rm --no-deps snapshot backup
python3 deployment/production/release.py up
```

Copy the completed snapshot to an encrypted off-host destination. Back up Caddy and Neo4j state separately when required by the recovery plan. Redis and RabbitMQ are outside this snapshot; the application database contains the durable tasks used by the Worker sweeps. When using the rebuilt Chroma override, preserve its alternate data volume separately. The base snapshot mounts the original Chroma volume.

To restore, point the recovery env file at a trusted snapshot and use a fresh Compose project or host. Keep the matching application release, PostgreSQL role names and password hashing settings available separately. Start only PostgreSQL, then run the helper before migrations, administrator bootstrap or the rest of the stack. The helper checks checksums and rejects a nonempty destination.

```sh
export COMPOSE_PROJECT_NAME=personalized-learning-recovery
set -- docker compose --env-file .env.production -f deployment/production/compose.yml -f deployment/production/compose.pgvector.yml
"$@" up -d --wait postgres
"$@" -f deployment/production/compose.backup.yml run --rm --no-deps snapshot restore-pgvector
python3 deployment/production/release.py up
```

Keep the recovery ingress separate from the source to avoid port conflicts or serving restored data publicly during rehearsal. If database restore or file extraction fails, preserve the source snapshot and repeat into a fresh isolated target. Verify authenticated attachment downloads, sample index queries and application access before resuming service. Never use `docker compose down -v` on a deployment.

Rollback the application image only when the release's migration is backward compatible. Otherwise restore the pre-migration database and matching file/index volumes together, then redeploy the previous image digests. Keep deployment manifests and image digests per release.

### Rehearse the rebuilt Chroma image

`compose.chroma-rebuilt.yml` selects the separately built Chroma image and mounts a new volume at its configured data directory. The original volume stays available for rollback. The rebuilt server still has an unresolved critical Chroma package finding, so this override is for compatibility and recovery rehearsals. Set `CHROMA_REBUILT_IMAGE` in the deployment env file to the exact reviewed image reference.

During a maintenance window, take a consistent backup and stop the stack to suspend index writes. Copy the existing index before starting the rebuilt candidate. The copy mounts the source read-only and refuses a nonempty destination.

```sh
docker compose --env-file .env.production -f deployment/production/compose.yml stop
docker compose --env-file .env.production -f deployment/production/compose.yml -f deployment/production/compose.chroma-rebuilt.yml run --rm --no-deps chroma-copy-index
docker compose --env-file .env.production -f deployment/production/compose.yml -f deployment/production/compose.chroma-rebuilt.yml up -d --wait
```

Compare collection counts, known document IDs and filtered query results with the source before resuming index writes. To revert during the rehearsal, stop the stack with both manifests and start it using the base manifest alone. That restores access to the original index as it stood at copy time. Reconcile or rebuild the index from matching source data before rollback if candidate writes have occurred.

## PostgreSQL vector configuration

`compose.pgvector.yml` runs text retrieval against PostgreSQL. Build the PostgreSQL 16 image from `Dockerfile.postgres-vector` for Linux amd64, then set `POSTGRES_IMAGE` to the reviewed registry digest. Build the backend with the PostgreSQL provider code. Keep `scripts/bootstrap_pgvector.py` with the reviewed deployment files because Compose mounts it read-only into the one-shot initializer.

Set `POSTGRES_APP_USER` and a separate `POSTGRES_APP_PASSWORD` in `.env.production`. Keep the existing PostgreSQL initialization role for migrations, administrator bootstrap and snapshot operations. The vector initializer installs the extension, creates its table and grants the runtime role access to data and sequences in `public`. Six APIs and both workers connect using this runtime role, which cannot create roles or persistent tables, own the vector table, or read the Alembic version table. These eight processes share one runtime role. Place additional runtime-only settings in an optional repository-root `.env.runtime` or set `PRODUCTION_APP_ENV_FILE` to an absolute path. Protect that file with `chmod 600` and keep operator credentials in `.env.production`.

`release.py` applies this configuration by default. The previous `--vector-postgres` flag remains supported. Legacy operations require `--legacy-chroma` and an explicit `CHROMA_IMAGE` digest in the legacy deployment's environment file.

For an existing index, stop application and knowledge workers and take a matching snapshot before changing the vector backend. Start PostgreSQL and run `postgres-vector-init` ahead of the application. Temporarily make the old index readable through its internal gateway, then run `python -m scripts.copy_chroma_to_pgvector --source-host chroma-gateway` in a one-off backend container with `CHROMA_MODE=postgres`. The importer requires a stopped-for-writes, 384-dimensional L2 source and an empty destination namespace. It copies the stored vectors in a single transaction. After validating counts, sample queries, permissions and publication, remove the old Chroma service containers while retaining their volumes and backups. The default release command refuses startup while a legacy Chroma container remains in the selected Compose project.

The database dump contains the pgvector index content. Use the pgvector PostgreSQL image and the `restore-pgvector` snapshot action when restoring into an empty target. This action restores objects as the target operator's database role and omits the source access grants. Start the pgvector stack afterward so the initializer provisions the target runtime role and grants before the APIs and workers start. [PostgreSQL 16 pg_restore documentation](https://www.postgresql.org/docs/16/app-pgrestore.html)

Rollback after new index writes requires reconciling or rebuilding the old index from matching data. The latest packaged backend image scan and PostgreSQL 16.16 runtime filesystem scan report zero critical advisories, with 14 and 12 high advisories respectively. One PostgreSQL match conflicts with the pgvector advisory's affected range. PostgreSQL 16.16 opened a 16.15 volume containing 20,000 vectors and preserved all sampled nearest-neighbor results. Review the remaining advisories and target-scale performance before cutover. See [the rehearsal](evidence/20261121/pgvector.md), [16.16 upgrade checks](evidence/20261121/postgres-16.16.md), and [scan results](evidence/20261121/image-scan.md).

## Known constraints

The computer networking corpus rehearsal validated incremental rebuild and source retrieval for six queries. The pgvector manifest now uses the shared knowledge volume, so keep it with the database snapshot and run a scoped reindex after updating corpus exclusions. The source-based checks and remaining verification are recorded in [corpus retrieval evidence](evidence/20261121/corpus-retrieval.md).

The runtime account separation and pgvector snapshot restore passed in two isolated local Compose projects. The recovered deployment reused the original accounts and matched the source attachment hash, access permissions and filtered vector query. See [runtime role and recovery evidence](evidence/20261121/pgvector-runtime-role.md).

- This is a single-host Compose deployment; it is not highly available and has no automatic failover.
- Chroma, Neo4j, PostgreSQL, RabbitMQ and Redis image versions must be reviewed and pinned to immutable digests for each release.
- The app's local upload and knowledge files are on named Docker volumes. Storage capacity, backup retention, malware scanning, and privacy retention policy remain operator responsibilities.
- The current health routes are liveness checks; database and vector-index readiness need operational smoke checks before declaring the service ready.
- Alembic offline SQL generation fails at revision `20261016_0009`, which inspects the live connection. The deployment command uses online migrations. The selected PostgreSQL image and target database copy still need release-specific validation.

Local persistent Chroma development requires `pip install -e ".[local-chroma]"`; the production lock intentionally includes only the HTTP client and explicit MiniLM dependencies. Do not install full and thin distributions together into the production image.

`Dockerfile.chroma` uses a separate hash lock to rebuild the compatible server on Trixie. Both Trixie images built successfully. Image findings and the release limits are recorded in [the scan report](evidence/20261121/image-scan.md).
