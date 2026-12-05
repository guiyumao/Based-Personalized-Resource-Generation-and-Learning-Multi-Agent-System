"""Run the cross-role business closed-loop suite against an isolated stack.

The always-on public stack binds 8001/8004/8005/8006 but its service processes
are launched without DATABASE_URL, so they fall back to the packaging snapshot
(./learning_system.db) which deliberately has no demo accounts. This harness
starts a private stack on alternate ports, all pointed at a chosen database,
runs scripts/demo_role_use_cases.py against it via its DEMO_*_API overrides, and
tears the private stack down in a finally block. It never touches the public
stack or the database contents directly.

Usage:
    python scripts/run_role_usecases_isolated.py \
        --db artifacts/local-start-20261019/runtime.sqlite \
        --evidence-dir deployment/production/evidence/20261121/role-usecases
"""

from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]

SERVICES = {
    "user": ("services.user_service.app.main:app", 8001, "DEMO_USER_API"),
    "evaluation": ("services.evaluation_service.app.main:app", 8004, "DEMO_EVAL_API"),
    "teacher": ("services.teacher_service.app.main:app", 8005, "DEMO_TEACHER_API"),
    "system": ("services.system_service.app.main:app", 8006, "DEMO_SYSTEM_API"),
}


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, help="Database file consumed by the isolated stack")
    parser.add_argument("--evidence-dir", default="")
    parser.add_argument("--per-student", type=int, default=10)
    args = parser.parse_args()

    db_path = (ROOT / args.db).resolve() if not Path(args.db).is_absolute() else Path(args.db)
    if not db_path.exists():
        parser.error(f"database not found: {db_path}")

    # Local HTTP must bypass the host proxy, otherwise 127.0.0.1 is hijacked.
    env = dict(os.environ)
    for key in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "all_proxy"):
        env.pop(key, None)
    env["DATABASE_URL"] = f"sqlite+pysqlite:///{db_path.as_posix()}"
    env["CHROMA_MODE"] = "http"
    # No broker is started in this harness. Keep pika's connect failure fast so
    # each answer submission is not stalled by default retry backoff (the event
    # publish happens after persistence and is not part of the grading result).
    env["RABBITMQ_URL"] = (
        "amqp://guest:guest@127.0.0.1:5672/"
        "?connection_attempts=1&retry_delay=1&socket_timeout=1"
    )

    ports = {name: free_port() for name in SERVICES}
    processes: list[tuple[str, subprocess.Popen]] = []
    logs: list = []

    def wait_healthy(name: str, port: int, proc: subprocess.Popen) -> None:
        url = f"http://127.0.0.1:{port}/health"
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"{name} exited during startup (code {proc.returncode})")
            try:
                if httpx.get(url, timeout=1, trust_env=False).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.3)
        raise TimeoutError(f"{name} did not become healthy on port {port}")

    try:
        for name, (module, _default_port, _env_key) in SERVICES.items():
            port = ports[name]
            log = (ROOT / "artifacts" / f"_isolated_{name}_{port}.log").open("w", encoding="utf-8")
            logs.append(log)
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", module, "--host", "127.0.0.1", "--port", str(port)],
                cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
            )
            processes.append((name, proc))
            wait_healthy(name, port, proc)
            print(f"[isolated] {name} healthy on {port}", flush=True)

        run_env = dict(env)
        for name, (_module, _default_port, env_key) in SERVICES.items():
            run_env[env_key] = f"http://127.0.0.1:{ports[name]}"
        cmd = [
            sys.executable, str(ROOT / "scripts" / "demo_role_use_cases.py"),
            "--db", str(db_path), "--per-student", str(args.per_student),
        ]
        if args.evidence_dir:
            out = Path(args.evidence_dir)
            out = out if out.is_absolute() else ROOT / out
            out.mkdir(parents=True, exist_ok=True)
            cmd += ["--evidence-dir", str(out)]
        result = subprocess.run(cmd, cwd=ROOT, env=run_env)
        return result.returncode
    finally:
        for name, proc in reversed(processes):
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
            print(f"[isolated] {name} stopped", flush=True)
        for log in logs:
            log.close()


if __name__ == "__main__":
    raise SystemExit(main())
