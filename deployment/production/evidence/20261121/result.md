# Local Compose smoke test · 2026-11-21

The stack used its own Compose network and volumes, with Caddy bound to loopback HTTP. The rebuilt images supplied the application and proxy configuration. The test used generated accounts and no external model credentials.

- Clean PostgreSQL migration reached `20261022_0042`; administrator bootstrap succeeded.
- SPA deep link and six API health routes returned 200. API docs returned 404. The agent capabilities endpoint returned 401 without a token and 200 after administrator login.
- A teacher created a class and assigned homework. An enrolled student uploaded a text attachment and submitted the assignment. The student and teacher downloaded the original bytes, an unrelated student received 403, and an anonymous request received 401. Teacher review succeeded.
- The teacher process ran as UID 10001 and could write to a fresh attachment volume owned by UID 10001.
- PostgreSQL custom-format dump and restore to a second database in the same instance preserved migration head and the counts of three submissions and three attachment rows from the smoke attempts.

The test project and temporary volumes were removed. Public TLS, off-host restore, restore of attachment bytes, and full worker recovery remain pending. See [image scan results](image-scan.md) for the security findings.
