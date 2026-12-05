# RabbitMQ 4.4.1 release rehearsal

RabbitMQ 4.4.1 is in community support. The production build starts from the official Alpine manifest `sha256:6bf98f3f634a57951103efe3e9ff866b5d8b3faa35cc7be12b2ce052d8367a12`, then installs `libcrypto3` and `libssl3` 3.5.9-r1 and zlib 1.4-r0 from Alpine 3.24. The verified Linux amd64 image ID is `sha256:91575094a99874de964b44b23eb08338f29303e2adc6d95320286d9695690e6d`. [RabbitMQ support dates](https://www.rabbitmq.com/release-information)

| Local image | Critical | High | Reports |
| --- | ---: | ---: | --- |
| Official 4.4.1 Alpine | 1 | 5 | [SARIF](rabbitmq-4.4.1-scout.sarif) · [SPDX](rabbitmq-4.4.1.spdx.json) |
| Patched 4.4.1 Alpine | 0 | 1 | [SARIF](rabbitmq-4.4.1-patched-scout.sarif) · [SPDX](rabbitmq-4.4.1-patched.spdx.json) |

Docker Scout indexed the exact local image IDs. The only remaining result is CVE-2026-107891 for musl 1.2.6-r3. Alpine's v3.24 amd64 stable repository still offered r3 during the check. The original zlib-labelled CVE-2026-4738 refers to a copy of zlib embedded in GDAL according to Debian's advisory. Its raw scanner result is retained in the baseline report, and the patched image's raw report omits the match. [Alpine stable musl package](https://pkgs.alpinelinux.org/package/v3.24/main/x86_64/musl) · [Debian CVE record](https://security-tracker.debian.org/tracker/CVE-2026-4738)

The rehearsal used two disposable Compose projects with the rebuilt frontend, the corpus backend and PostgreSQL 16.16/pgvector. The packaged application publisher sent a persistent message, an explicit NACK caused marked redelivery, and a RabbitMQ restart preserved the queued message. A final ACK emptied the queue. The path Worker claimed its initial task through the actual broker with the test's compensation sweep disabled. After SIGKILL and simulated lease expiry, the replacement recorded the interruption, ignored duplicate delivery, and used the real database sweep to finish a new unmessaged task. The assistant's read-only recovery completed on attempt two with a single assistant message. Model work was replaced by deterministic test behavior.

The same patched broker image passed local HTTPS, six API health checks, the teacher/student homework flow, knowledge publication and withdrawal, and a snapshot restore into an empty second project. The restore preserved the original attachment hash and permissions, a filtered MiniLM query, migration `20261022_0042`, five test accounts and 189 vector records. Broker restart durability was tested separately above because the application snapshot excludes broker files.

```sh
docker build -f deployment/production/Dockerfile.rabbitmq -t personalized-learning-rabbitmq:4.4.1-patched .
python deployment/production/evidence/20261121/pgvector-role-smoke.py \
  --broker-checks --local-tls --frontend-image personalized-learning-frontend:ingress-patched
```

This rehearsal used fresh broker data. RabbitMQ documents 4.2.x as the intermediate rolling upgrade from 3.13.x to 4.4.x. Real legacy queue data and a target-host upgrade remain unverified. [Upstream upgrade compatibility](https://www.rabbitmq.com/docs/upgrade)
