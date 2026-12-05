# Worker process recovery

Tested in a dedicated Compose project with clean PostgreSQL and RabbitMQ. Backend image ID: `sha256:fbf5b7c4ff961ab62ee96cf44118ee90be7ea076eb48be34b1bfb7abf9d408ea`.

- A path Worker claimed a task published to RabbitMQ. Its heartbeat advanced while the task was in flight. The harness sent SIGKILL and moved the persisted lease timestamps beyond the expiry threshold. A replacement Worker ended the interrupted task as `FAILED / WORKER_INTERRUPTED`. Duplicate delivery did not replay it, and a new task without broker delivery completed through the database sweep.
- An assistant process claimed a read-only profile task and was killed. After advancing the persisted lease past expiry, a replacement completed the task on attempt two, with one assistant message in storage.
- A focused regression test confirmed an active heartbeat preserves a running path task and a late worker result cannot overwrite an interruption. Nine local tests passed across the path and assistant suites.
- Full Compose startup and the six API, login, attachment authorization, and homework flow smoke checks passed with this image.

The path harness supplies deterministic work in place of the model workflow, so the exercise covers worker state and persistence rather than provider behavior. The test advanced persisted timestamps to exercise expiry without waiting a full production interval. It used no paid model calls. This backend image still requires its own release scan.
