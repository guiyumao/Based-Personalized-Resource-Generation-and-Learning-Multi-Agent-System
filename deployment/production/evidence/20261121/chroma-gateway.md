# Internal vector gateway verification

Tested using a separate Compose project with a loopback HTTP ingress, a fresh PostgreSQL database and a fresh Chroma volume. Backend image ID: `sha256:7a784082de7f80cd710eb13fce60e89a063899ef6dd5bafeb983825040067c4e`.

- Vector network marked internal. The raw Chroma hostname did not resolve from the application network, and a direct TCP connection from that network failed.
- The one-time collection initializer exited with code 0. The application opened the initialized collection through the gateway and passed explicit-vector upsert, count, get, metadata-filtered query and deletion.
- Ordinary collection creation, update, deletion and listing requests through the gateway returned HTTP 403. The check sends no exploit payloads.
- Full Compose startup and the existing proxy, authentication and classroom homework smoke test passed. The targeted RAG and Chroma tests passed (31 tests).

The deployment still uses the official Chroma compatibility image. The gateway limits network and API access, while the vulnerable server package remains installed. Text embedding, worker task recovery, public HTTPS, and production backup and restore still require their own acceptance checks.
