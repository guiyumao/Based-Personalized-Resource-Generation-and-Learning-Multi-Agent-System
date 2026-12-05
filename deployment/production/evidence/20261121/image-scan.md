# Release candidate image scan

Docker Scout 1.20.3 exported SPDX SBOMs from the local Linux amd64 image IDs and scanned the SBOMs. Counts are unique advisory IDs per severity per image.

| Image | Local image ID (SHA-256) | Critical | High | Report |
| --- | --- | ---: | ---: | --- |
| Backend with vector gateway support | `7a784082de7f80cd710eb13fce60e89a063899ef6dd5bafeb983825040067c4e` | 0 | 14 | [SARIF](backend-vector-gateway-scout.sarif) · [SPDX](backend-vector-gateway.spdx.json) |
| Earlier backend | `e490ba932163b79b1c62a3be543daeae344eca430addd00d7e096b7d36ea1831` | 0 | 14 | [SARIF](backend-final-scout.sarif) · [SPDX](backend-final.spdx.json) |
| Frontend | `b23c733cf8b6136265fd3b462d0ff97ddc236c003a9c74ffc30dd863e868e06f` | 0 | 4 | [SARIF](frontend-final-scout.sarif) · [SPDX](frontend-final.spdx.json) |
| Frontend with rebuilt ingress | `aaa8d8205402ad4289e848d4db154feb9a4ad2a207337c5deee258cbcb76fab9` | 0 | 1 | [SARIF](ingress-patched-scout.sarif) · [SPDX](ingress-patched.spdx.json) · [Build evidence](ingress-patched.md) |
| Patched RabbitMQ 4.4.1 | `91575094a99874de964b44b23eb08338f29303e2adc6d95320286d9695690e6d` | 0 | 1 | [SARIF](rabbitmq-4.4.1-patched-scout.sarif) · [SPDX](rabbitmq-4.4.1-patched.spdx.json) · [Broker evidence](rabbitmq-4.4.1.md) |
| Standalone Chroma | `2f38b23bb985aa747a04ef0301fb3587caeaf6b519dde34986c979dbcd757974` | 1 | 6 | [SARIF](chroma-final-scout.sarif) · [SPDX](chroma-final.spdx.json) |
| Backend with corpus retrieval fixes | `81042d3edd70414952c75c49c09405f4b281c6f3c0d26b0637486c49f03e5393` | 0 | 14 | [SARIF](corpus-backend-scout.sarif) · [SPDX](corpus-backend.spdx.json) |

The corpus backend's Docker Scout image scan retains the `setuptools` vendor metadata match `CVE-2025-47273`, which did not appear in the previous Syft runtime filesystem scan. The scan sources differ, so the raw counts alone do not establish a new installed dependency.

- Backend high findings primarily concern Debian OpenSSL, Kerberos, libxml2 and Expat. Scout reports no fixed Trixie package for those findings. The setuptools 70.3.0 entry comes from pip's vendor SBOM, while runtime metadata reports setuptools 84.2.1. It remains open pending review of the vendored code.
- The rebuilt frontend uses a static Caddy runtime with updated x/net and compress. The Alpine musl finding and both patched Go findings are absent. The remaining high finding concerns go-jose v3. [Go JOSE advisory](https://github.com/go-jose/go-jose/security/advisories/GHSA-mgcc-cww5-fp2q)
- Standalone Chroma 0.6.3 includes [CVE-2026-45833](https://github.com/advisories/GHSA-36p7-vc44-83pf), for which the advisory lists no patched version. A base image upgrade does not remove the finding in the Python application package. The production sample still points to the official compatibility image.

The scanned files were generated from local builds and are present under this evidence directory in the working tree.

## PostgreSQL vector candidate

The following scans used Syft 1.57.2 to catalog each exact image's visible runtime filesystem and Docker Scout 1.20.3 to match advisories from the SPDX inventory. The SBOM containers were read-only and had no network access or deployment data. This inventory covers installed runtime files. It excludes files present only in lower image layers.

| Image | Local image ID (SHA-256) | Critical | High | Report |
| --- | --- | ---: | ---: | --- |
| Packaged pgvector backend | `5174161f91ae18eb3d98e7029ed88f8f5ae034f95235e253c9731ac4316f9c64` | 0 | 13 | [SARIF](pgvector-backend-runtime-scout.sarif) · [SPDX](pgvector-backend-runtime.spdx.json) |
| Original pgvector PostgreSQL | `4b74132d5a8a11909dceeed5bb48589872d425b8280537da31151a65ee3f4aa8` | 4 | 45 | [SARIF](pgvector-postgres-runtime-scout.sarif) · [SPDX](pgvector-postgres-runtime.spdx.json) |
| pgvector PostgreSQL with setpriv | `7e6ec2e5e45c1f76a0b1a5e19372e1999179a14ece9546513551ed112740efb5` | 0 | 15 | [SARIF](pgvector-postgres-setpriv-runtime-scout.sarif) · [SPDX](pgvector-postgres-setpriv-runtime.spdx.json) |
| pgvector PostgreSQL 16.16 with Debian zlib fix | `51855cd1338fe3ac61873b59f85ccd3b9c9f3d143a4b91def820ab02e3bef589` | 0 | 12 | [SARIF](pgvector-postgres-16.16-runtime-scout.sarif) · [SPDX](pgvector-postgres-16.16-runtime.spdx.json) |

All four critical PostgreSQL image findings matched Go 1.24.6 standard-library metadata in `/usr/local/bin/gosu`. The rebuilt candidate uses Debian `setpriv` for the upstream entrypoint's privilege drop, and the match is absent from its runtime scan. Clean initialization and existing-volume startup passed; SQL verified the server process used a nonzero UID and the pgvector extension was still 0.8.7. The existing-volume test preserved the Alembic revision, a homework submission, and the withdrawn knowledge candidate.

The 16.16 image no longer reports the previous APT and two zlib high matches. The raw report retains CVE-2026-103484 against the distro package `postgresql-16-pgvector`; its installed package is `0.8.7-1.pgdg13+2` and SQL confirms extension version `0.8.7`. PostgreSQL's advisory lists versions before 0.8.7 as affected, and upstream identifies 0.8.7 as the fix. Keep this verification with the scanner report for review. [pgvector security release](https://www.postgresql.org/about/news/pgvector-087-released-3392/) · [CVE affected range](https://nvd.nist.gov/vuln/detail/cve-2026-103484)
