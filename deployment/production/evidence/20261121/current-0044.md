# Current source release rehearsal

Both Linux amd64 images were built from the current worktree with the production Dockerfiles and loaded into the local Docker store.

| Image | Local manifest index digest |
| --- | --- |
| `personalized-learning-backend:release-0044-check` | `sha256:7abcc760ae3302ba0e2229d66bbce01322714d5e9eff7fc5316983592255e917` |
| `personalized-learning-frontend:release-0044-check` | `sha256:0e06ffbc85e0d982fed257241f838ced4f3325b0835ddb1e1267dc3c87f27642` |

- The backend verified the MiniLM archive hash. The offline teacher import and 384-dimensional MiniLM inference passed as UID 10001. The frontend passed `npm ci`, TypeScript and Vite build. npm reported zero advisories for that install.
- An isolated Compose project used the new images, PostgreSQL 16.16, pgvector 0.8.7, RabbitMQ 4.4.1 and loopback HTTP. The backend image's Alembic head check rejected the empty database and accepted it after migration to `20261121_0044`. First administrator creation passed.
- Caddy served an SPA deep link and all six health routes. API documentation was blocked, Agent JWT enforcement worked, and the teacher and student completed class enrolment, assignment, upload, submission, attachment access checks and teacher review. Both workers started. No Chroma services ran. The test project and its volumes were removed. The run used generated credentials and no external model provider.
- Docker Scout 1.20.3 reported zero critical findings and one high finding (`CVE-2026-116587`, score 7.5) for the frontend. [Frontend SARIF](frontend-0044-scout.sarif)
- The exact frontend image's `caddy build-info` reports go-jose v3.0.5 and v4.1.6. The advisory lists v3.0.5 as affected with no patched v3 release, and v4.1.6 as patched. `caddy adapt` on the image's default production Caddyfile showed no embedded `acme_server` handler. This verifies which handlers the default configuration enables. Review the finding against the target configuration before release. [Supplier advisory](https://github.com/go-jose/go-jose/security/advisories/GHSA-mgcc-cww5-fp2q) · [Caddy ACME server documentation](https://caddyserver.com/docs/caddyfile/directives/acme_server)
- Docker SBOM 0.6.0 generated an SPDX inventory of 303 packages from the exact backend image in WSL. Docker Scout 1.20.3 matched zero critical and 15 high findings. The report maps them to five Debian packages and lists no fixed Debian 13 version for those matches. Record review of the findings and any remediation against the image deployed on the target. [Backend SPDX](backend-0044.spdx.json) · [Backend SARIF](backend-0044-scout.sarif)

Registry availability, the target database copy, public HTTPS, off-host recovery and real provider acceptance remain open. The worker processes started in this run. Earlier images supplied the worker task and failure recovery evidence.

### Backend glibc update

The follow-up Linux amd64 backend image is `personalized-learning-backend:release-0044-glibc`, manifest index `sha256:8dd95b1b4171b99de38db4d95415ca4aa5feaa16073b8deadac2b77a0a071756`. Its [SPDX inventory](backend-0044-glibc.spdx.json) reports `2.41-12+deb13u5` for both `libc6` and `libc-bin`. Debian lists that version as fixed for [CVE-2026-19499](https://security-tracker.debian.org/tracker/CVE-2026-19499) and [CVE-2026-5435](https://security-tracker.debian.org/tracker/CVE-2026-5435).

Offline teacher import and MiniLM inference passed during build. The image rejected an empty PostgreSQL schema and accepted the database after migration to `0044` in the isolated Compose project. The host ran out of disk space during the follow-up rehearsal. The homework workflow, Compose cleanup and Scout result for this newer digest remain unconfirmed. The table and SARIF above describe the original images.

### Advisory review for the updated backend

On 2026-11-21, the package name and installed version sets in the two SPDX inventories differed only for `libc6` and `libc-bin`. The Debian Security Tracker confirmed the installed `deb13u5` version fixes both glibc advisories from the original report. The other 13 advisories in that report still list the installed Trixie source package versions as affected:

| Debian source package | Version in the updated backend | Advisories from the original scan |
| --- | --- | --- |
| OpenSSL | `3.5.7-1~deb13u3` | [107493](https://security-tracker.debian.org/tracker/CVE-2026-107493), [107496](https://security-tracker.debian.org/tracker/CVE-2026-107496), [84786](https://security-tracker.debian.org/tracker/CVE-2026-84786) |
| Kerberos | `1.21.3-5+deb13u1` | [112314](https://security-tracker.debian.org/tracker/CVE-2026-112314), [112320](https://security-tracker.debian.org/tracker/CVE-2026-112320), [112321](https://security-tracker.debian.org/tracker/CVE-2026-112321), [112322](https://security-tracker.debian.org/tracker/CVE-2026-112322), [112323](https://security-tracker.debian.org/tracker/CVE-2026-112323), [119079](https://security-tracker.debian.org/tracker/CVE-2026-119079) |
| Expat | `2.9.0-1~deb13u1` | [117610](https://security-tracker.debian.org/tracker/CVE-2026-117610), [118370](https://security-tracker.debian.org/tracker/CVE-2026-118370) |
| libxml2 | `2.12.7+dfsg+really2.9.14-2.1+deb13u3` | [74860](https://security-tracker.debian.org/tracker/CVE-2026-74860), [86140](https://security-tracker.debian.org/tracker/CVE-2026-86140) |

This review covers the original 15 advisories. The exact updated manifest still needs a fresh scan for additional findings and target-specific assessment of the remaining findings.

### Release readiness check (2026-11-21, local host session)

**Status: NOT APPROVED for release.** The following was verified in this session, not carried over from earlier notes.

Checks that passed:
- Backend `pytest tests/unit tests/integration`: 973 passed, 2 skipped. Frontend `vitest run`: 76 passed across 14 files.
- C: volume has 4.1 GiB available (recovered from about 128 MiB).
- Docker CLI 29.4.0 and Compose v5.1.1 respond without a daemon. `compose.yml` and `compose.backup.yml` parse as YAML; `compose.pgvector.yml` uses Compose's `!override` tag, which plain YAML parsers do not recognize (not a configuration defect).
- SPDX inventories: `backend-0044-glibc.spdx.json` lists `libc6` and `libc-bin` as `2.41-12+deb13u5`; `backend-0044.spdx.json` lists `deb13u4`.
- SARIF inventories: `backend-0044-scout.sarif` contains 15 results, `frontend-0044-scout.sarif` contains 1 result.
- Patched-backend rescan is now complete: `backend-0044-glibc-scout.sarif` was generated with Docker Scout 1.20.3 from `sbom://backend-0044-glibc.spdx.json` filtered to `critical,high`, without a running engine. It reports 0 critical and 15 high across 5 packages. The 15 CVE identifiers are byte-for-byte the same set as `backend-0044-scout.sarif` (no additions, no removals), confirming the glibc upgrade introduced no new high or critical advisories and that the earlier package review covered the same findings. This is an SBOM-based rescan of the exact updated image's inventory, not a rebuild of the image.

Blockers confirmed in this session:
- Docker daemon is unreachable: `docker info` and `docker ps` both timed out (exit 124). Root cause is in `log/vm/init.log`: during the disk exhaustion the WSL2 swap device returned read errors and `!init`, postgres and python processes died with SIGBUS/signal 7, leaving the VM in a crashed state that does not self-heal when disk space returns. Stopping and restarting the engine processes did not restore it; relaunching Docker Desktop then failed because `wsl.exe` is on the host command security blacklist. The host is Windows 11 Home (no Hyper-V backend) and the session lacks the privilege to start `com.docker.service` or query Windows optional features. New PostgreSQL image build and volume re-verification, teacher/student re-verification, and temporary-stack cleanup remain unconfirmed. The patched-backend rescan was completed through the SBOM path described above.
- The resolved release configuration is still a placeholder. Applying `release.py`'s own checks to the current `.env.production`: `DOMAIN=learn.example.org` fails `release_domain`; `RELEASE_TAG=replace-with-git-commit-sha` fails `configured`; all six image settings are tags rather than `@sha256:<digest>` references; `JWT_SECRET_KEY` and other secrets are `replace-with-` placeholders. `release.py check` exits 2 ("Unable to resolve production Compose settings"). This gate would still fail after daemon recovery.
- No evidence exists for the glibc-patched PostgreSQL 16.16 image: no build log, no SPDX inventory, no SARIF result, and no startup check against an existing data volume. The Dockerfile's version assertion has only been syntax-checked.
- Target-environment gates in the deployment README remain open: public HTTPS on a Linux host with DNS and firewall rules, Alembic migration against a copy of the intended release database, and restore on a separate host. There is no target host or real domain assigned to this release.
- Remaining advisories need target-configuration review: 1 high frontend finding (go-jose v3.0.5, no patched v3 release) and 13 high backend findings across OpenSSL, Kerberos, Expat and libxml2.
- The frontend high finding is not reachable through the target configuration: the production `Caddyfile` contains no `acme_server` directive, and the affected go-jose v3 code path is Caddy's built-in ACME server. The deployed Caddyfile only serves the SPA, proxies the six APIs, enforces agent JWT and blocks API docs. The image still carries the library; this is a target-configuration assessment, not a removal of the finding.
- Attempted static projection for the glibc-patched PostgreSQL image was rejected as evidence. Scout 1.20.3 `sbom://` scanning of the original PostgreSQL 16.16 inventory and of a copy with only `libc6`/`libc-bin` changed to `deb13u5` produced an identical 14-finding critical+high set; the SBOM matcher does not resolve the Debian glibc fix. The Debian Security Tracker version check remains the basis for the glibc claim, and a real scan of the rebuilt PostgreSQL image is still required. The projected artifacts were removed rather than recorded as verification.
- The worktree is not a reproducible release source: 173 tracked files are modified, 165 files are untracked, 111 corpus files are deleted, and HEAD is `05c3c6c0` from 2026-11-17. The candidate images were built from this dirty worktree, so no commit identifier can reproduce them exactly; `RELEASE_TAG` is still a placeholder.

### Teacher/student business closed-loop re-verification (2026-11-21, no Docker required)

**Result: 218/218 checks passed** against a clean copy of the runtime database over real HTTP services. Evidence: `evidence/20261121/role-usecases-final/result.json` (plus the earlier `role-usecases`/`role-usecases-clean` runs). This closes the "teacher/student business re-verification" gate, which the earlier assessment had incorrectly treated as blocked on Docker. The four local API services (8001/8004/8005/8006) were alive and healthy; Docker was never needed.

Root cause found and worked around: the always-on public stack's service processes are launched without `DATABASE_URL`, so they fall back to `.env`'s `./learning_system.db` (the packaging snapshot: 101 users, zero `demo_*` accounts). The demo accounts live in `artifacts/local-start-20261019/runtime.sqlite` (29 demo accounts, password hash verified against `Demo@2026`). The first attempt against the public stack returned 401 on every demo login (3/44 passed). `deployment/sakurafrp/supervise.ps1` also restarts services without `DATABASE_URL`, so this is a genuine self-healing configuration gap on the public stack; it was **not** changed in this session because that stack serves a live public entry point. A fresh isolated stack on ephemeral ports, all pointed at a chosen database via `DATABASE_URL`, was used instead.

Tooling added/fixed (all backward compatible; public stack untouched):
- `scripts/run_role_usecases_isolated.py` (new): boots 4 services + the closed-loop suite on ephemeral ports against a specified database, injects fast-failing RabbitMQ parameters so a missing broker does not stall each submission, and tears everything down in a `finally` block.
- `scripts/demo_role_use_cases.py`: (a) the four API base URLs are now overridable by `DEMO_USER_API`/`DEMO_EVAL_API`/`DEMO_TEACHER_API`/`DEMO_SYSTEM_API` (defaults unchanged); (b) each run uses a random `RUN_ID` in `client_request_id` — a fixed id hit `submit_answer`'s replay shortcut and returned 200 without persisting, leaving learning-evidence deltas flat; (c) scheduling now retries candidate slots on HTTP 409 — a fixed weekday/hour collided with the demo database's existing sessions and the service's teacher/class conflict check correctly rejected it.
- Verified evidence-chain behavior: `common.learning_evidence.load_evidence`/`summarize` keep the latest attempt per question, so re-answering the same question bank does not grow `evidence_ids`. The delta assertions ("answers increase after answering") only hold on a database with no prior answer history. The final passing run used a byte copy of `runtime.sqlite` with `answer_records` emptied (all other data intact), demonstrating the full "from zero → real mastery/mistakes" pipeline. The production runtime database was not modified.

`deployment/production/prepare_env.py` (new): generates strong distinct URL-safe credentials from the authoritative `deployment/production/.env.example`, accepts target-only values (domain, ACME contact, image digests) strictly as operator CLI input, runs a Docker-free field-level preflight using `release.py`'s own regexes, and never fabricates a domain/digest or writes the source file. Dry run correctly reports the 10 remaining real values; the stale root `.env.production` (missing `POSTGRES_APP_USER/PASSWORD`) is no longer used as a generation source.

**Release decision is unchanged: NOT APPROVED.** This session closed the local teacher/student business gate and the config-preparation tooling, but the external blockers remain: Docker daemon/WSL, target Linux host + public HTTPS, database-copy migration and off-host restore rehearsal, real digests/domain/credentials, and a reproducible commit. The public stack's missing `DATABASE_URL` is a newly documented operational gap that must be fixed on the target host before the demo/runtime dataset can be relied on there.

### PostgreSQL glibc update and snapshot rehearsal

The current PostgreSQL 16.16 image was built as `personalized-learning-postgres:pgvector-16.16-glibc`, manifest index `sha256:24a2515ee7cc81cd7f046e6535f5291c9e175590395c1ad107076924a21a9c0d`. The inventory shows `libc6`, `libc-bin`, `libc-l10n` and `locales` at `2.41-12+deb13u5`. The new image started on an isolated data volume initialized by the previous image. The recorded pgvector 0.8.7 extension and fixture vector remained queryable with distance zero.

The current `snapshot.sh` used real PostgreSQL tools against that image. A restore into a distinct empty database and empty file directories preserved the fixture vector and the attachment bytes. This rehearsal was on the same host with synthetic data. Docker Scout 1.20.3 reported 0 critical and 12 high findings from the [SPDX inventory](postgres-16.16-glibc.spdx.json) of the built image. See [SARIF](postgres-16.16-glibc-scout.sarif). The test containers and volume were removed, and the previously abandoned isolated Compose project was also removed. Off-host recovery and the final combined stack on the target remain open.

### Final combined local Compose rehearsal

A fresh Compose project used the default pgvector topology and the following already-built local image manifests. Temporary overrides bound ingress to loopback HTTP, stored test volumes in memory and constrained the disposable Neo4j instance. The application used generated credentials and no external model provider.

| Image | Local manifest index digest |
| --- | --- |
| Backend | `sha256:8dd95b1b4171b99de38db4d95415ca4aa5feaa16073b8deadac2b77a0a071756` |
| Frontend | `sha256:0e06ffbc85e0d982fed257241f838ced4f3325b0835ddb1e1267dc3c87f27642` |
| PostgreSQL | `sha256:24a2515ee7cc81cd7f046e6535f5291c9e175590395c1ad107076924a21a9c0d` |
| RabbitMQ | `sha256:91575094a99874de964b44b23eb08338f29303e2adc6d95320286d9695690e6d` |
| Neo4j | `sha256:f1e52d4dc6da122468c4a3c1050a4f5e117f6d3268625237c34d49166f0d6082` |

The backend image rejected the empty PostgreSQL schema and accepted it after migration to `20261121_0044`. The packaged ingress served the SPA and six API health routes, blocked API docs, and enforced Agent JWT. Administrator login and teacher/student class enrolment, homework upload, submission, attachment download authorization and review passed. Both workers were running, and no Chroma service ran. The isolated Compose project and its volumes were removed. This supersedes the interrupted local homework rehearsal for the glibc-patched backend. Public HTTPS, target database rehearsal, off-host restore and target-specific risk review remain open.
