"""Exercise the release guard without starting any services."""

import io
import os
import re
import runpy
import secrets
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch


production = Path(__file__).resolve().parents[2]
guard = production / "release.py"
sample = production / ".env.example"
test_env = {
    key: value for key, value in os.environ.items()
    if not key.startswith(("COMPOSE_", "POSTGRES_", "RABBITMQ_", "NEO4J_"))
    and key not in {
        "DOMAIN", "ACME_EMAIL", "BACKEND_IMAGE", "FRONTEND_IMAGE", "REDIS_IMAGE", "CHROMA_IMAGE",
        "PRODUCTION_APP_ENV_FILE",
    }
}


def run(path, command="check", *flags, **override):
    args = [sys.executable, str(guard), command, "--env-file", str(path), *flags]
    result = subprocess.run(
        args,
        text=True, encoding="utf-8", capture_output=True, env={**test_env, **override},
    )
    return result.returncode, result.stdout + result.stderr


with tempfile.TemporaryDirectory(prefix="release-config-smoke-") as directory:
    path = Path(directory) / "release.env"
    fixture = sample.read_text(encoding="utf-8")
    path.write_text(fixture, encoding="utf-8")
    path.chmod(0o600)
    code, result = run(path, "up")
    assert code == 2 and "DOMAIN" in result and "@sha256" in result
    assert "replace-with-" not in result

    fixture = fixture.replace("learn.example.org", "learn.check-production.com")
    fixture = fixture.replace("ops@example.org", "ops@check-production.com")
    fixture = re.sub(
        r"^(BACKEND_IMAGE|FRONTEND_IMAGE|RABBITMQ_IMAGE|POSTGRES_IMAGE)=.*$",
        lambda m: f"{m[1]}=registry.check-production.com/{m[1].lower()}@sha256:{'a' * 64}",
        fixture, flags=re.MULTILINE,
    )
    generated = {}
    for name in (
        "POSTGRES_PASSWORD", "RABBITMQ_PASSWORD", "NEO4J_PASSWORD", "JWT_SECRET_KEY",
        "PASSWORD_SALT", "DEFAULT_ADMIN_PASSWORD", "POSTGRES_APP_PASSWORD",
    ):
        generated[name] = secrets.token_hex(32)
        fixture = re.sub(rf"^{name}=.*$", f"{name}={generated[name]}", fixture, flags=re.MULTILINE)
    fixture = re.sub(r"^DEFAULT_ADMIN_PASSWORD=.*$", "DEFAULT_ADMIN_PASSWORD=", fixture, flags=re.MULTILINE)
    path.write_text(fixture, encoding="utf-8")
    assert run(path)[0] == 0
    assert run(path, "check", "--vector-postgres")[0] == 0
    assert run(path, "check", "--legacy-chroma")[0] == 2
    assert run(
        path, "check", "--legacy-chroma", CHROMA_IMAGE=f"registry.check-production.com/chroma@sha256:{'b' * 64}",
        REDIS_IMAGE=f"registry.check-production.com/redis@sha256:{'b' * 64}",
        POSTGRES_APP_USER="learning_app",
    )[0] == 0
    code, result = run(path, POSTGRES_APP_USER="learning_app")
    assert code == 2 and "separate PostgreSQL role" in result
    code, result = run(
        path, POSTGRES_APP_PASSWORD=generated["POSTGRES_PASSWORD"],
    )
    assert code == 2 and "separate value" in result
    runtime_env = path.with_name("runtime.env")
    runtime_env.write_text(
        f'EXTRA_CONFIG=prefix-{generated["POSTGRES_PASSWORD"]}-suffix\n', encoding="utf-8",
    )
    code, result = run(path, PRODUCTION_APP_ENV_FILE=str(runtime_env))
    assert code == 2 and "remove administrative credentials" in result
    assert all(value not in result for value in generated.values())
    code, result = run(path, "admin-bootstrap")
    assert code == 2 and "DEFAULT_ADMIN_PASSWORD" in result
    code, result = run(path, POSTGRES_PASSWORD=generated["RABBITMQ_PASSWORD"])
    assert code == 2 and "separate value" in result
    assert all(value not in result for value in generated.values())
    code, result = run(path, BACKEND_IMAGE="registry.check-production.com/backend:latest")
    assert code == 2 and "use an image reference" in result
    if os.name == "posix":
        path.chmod(0o644)
        code, result = run(path)
        assert code == 2 and "chmod 600" in result
        path.chmod(0o600)

    # Keep real Compose parsing, and simulate only daemon-dependent operations.
    release_main = runpy.run_path(str(guard))["main"]
    real_run = subprocess.run
    path.write_text(fixture.replace(
        "DEFAULT_ADMIN_PASSWORD=\n", f"DEFAULT_ADMIN_PASSWORD={generated['DEFAULT_ADMIN_PASSWORD']}\n",
    ), encoding="utf-8")
    for release_command in ("up", "admin-bootstrap"):
        for schema_status in (0, 1):
            operations = []

            def run_with_schema_result(args, **kwargs):
                if "config" in args:
                    return real_run(args, **kwargs)
                if args[:2] == ["docker", "ps"]:
                    return subprocess.CompletedProcess(args, 0, stdout="")
                assert args[-6:] == [
                    "migrate", "python", "-m", "alembic", "current", "--check-heads",
                ]
                operations.append("schema")
                return subprocess.CompletedProcess(args, schema_status, stderr=b"synthetic-secret")

            def launch(args, **kwargs):
                assert operations == ["schema"]
                if release_command == "up":
                    assert args[-4:] == ["up", "-d", "--no-build", "--wait"]
                else:
                    assert args[-1] == "admin-bootstrap"
                operations.append("launch")
                return 0

            captured = io.StringIO()
            with patch.dict(os.environ, test_env, clear=True), patch.object(
                sys, "argv", [str(guard), release_command, "--env-file", str(path)]
            ):
                with patch.object(subprocess, "run", run_with_schema_result), patch.object(
                    subprocess, "call", launch
                ), redirect_stdout(captured), redirect_stderr(captured):
                    try:
                        assert release_main() == 0 and schema_status == 0
                    except SystemExit as exc:
                        assert exc.code == 2 and schema_status != 0
            assert operations == (["schema"] if schema_status else ["schema", "launch"])
            assert "synthetic-secret" not in captured.getvalue()
    path.write_text(fixture, encoding="utf-8")

    if fixture_image := os.getenv("RELEASE_LEGACY_FIXTURE_IMAGE"):
        project = "release-legacy-fixture-" + secrets.token_hex(6)
        created = subprocess.run(
            ["docker", "create", "--pull", "never", "--name", project,
             "--label", f"com.docker.compose.project={project}",
             "--label", "com.docker.compose.service=chroma", fixture_image],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        try:
            code, result = run(path, "up", COMPOSE_PROJECT_NAME=project)
            assert code == 2 and "legacy Chroma container" in result
            print("PASS blocked pgvector startup over a legacy Compose project")
        finally:
            subprocess.run(["docker", "rm", created], check=True, capture_output=True)

print("PASS default pgvector, legacy configuration, role separation, digest, schema gate and secret redaction")
