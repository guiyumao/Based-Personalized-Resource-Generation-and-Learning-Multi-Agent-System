# Patched frontend ingress candidate

The 2026-11-21 Linux amd64 build used the pinned Go 1.27.4 builder and Caddy 2.11.9. The binary reports `golang.org/x/net` v0.62.0 and `github.com/klauspost/compress` v1.20.2. It runs in a scratch image with the CA bundle, Caddyfile and compiled Vue assets. Both Caddyfiles passed `caddy validate` with network access disabled.

The local Docker image ID is `sha256:aaa8d8205402ad4289e848d4db154feb9a4ad2a207337c5deee258cbcb76fab9`. Docker Scout 1.20.3 exported the [SPDX inventory](ingress-patched.spdx.json) from that ID and generated the [SARIF report](ingress-patched-scout.sarif). Counts below use unique advisory IDs in the SARIF and the same scanner method as the [previous ingress report](frontend-final-scout.sarif).

| High finding | Result in the new image |
| --- | --- |
| CVE-2026-78661, Go x/net | Absent after upgrading to v0.62.0 |
| CVE-2026-116591, klauspost/compress | Absent after upgrading to v1.20.2 |
| CVE-2026-107891, Alpine musl | Absent in the static runtime |
| CVE-2026-116587, go-jose v3 | Still reported for v3.0.5. The maintainer lists no patched v3 release. [Go JOSE advisory](https://github.com/go-jose/go-jose/security/advisories/GHSA-mgcc-cww5-fp2q) |

The exact image scan reports zero critical and one high advisory. The frontend build passed, and all 73 frontend tests passed in the pinned Node 22.23.5 build stage with networking disabled. The initial attempt to run Vitest on the Windows host used Node 22.14.0, below the installed Undici requirement of 22.19.0, so it stopped before running any test cases.

The same image passed the [isolated pgvector rehearsal](pgvector-role-smoke.py) with local HTTPS in both the source and recovery projects. The verifier trusted the Caddy local CA, checked the `localhost` certificate, negotiated HTTP/2 and downloaded a Zstandard-encoded Vue asset. It also verified six API health routes, login, the teacher/student homework workflow, attachment authorization, Worker publication and withdrawal, and recovery of the original attachment hash and filtered vector query. The recovered migration, account and vector counts were `20261022_0042 | 4 | 189`.

```sh
python deployment/production/evidence/20261121/pgvector-role-smoke.py \
  --local-tls --frontend-image personalized-learning-frontend:ingress-patched
```

Public DNS and ACME certificate issuance still require the selected server and domain.
