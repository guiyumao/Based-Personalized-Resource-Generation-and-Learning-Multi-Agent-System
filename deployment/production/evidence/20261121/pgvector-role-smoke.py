"""Rehearse pgvector role separation and snapshot recovery on local Docker."""
import argparse
import importlib.util
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parent
PRODUCTION = EVIDENCE.parents[1]
REPO = PRODUCTION.parents[1]
release_spec = importlib.util.spec_from_file_location("production_release", PRODUCTION / "release.py")
release = importlib.util.module_from_spec(release_spec)
release_spec.loader.exec_module(release)
RUNTIME_SERVICES = (
    "user-service", "agent-service", "resource-service", "evaluation-service",
    "teacher-service", "system-service", "assistant-worker", "path-worker",
)


def run(args, *, data=None, capture=False, status=0):
    result = subprocess.run(args, text=True, encoding="utf-8", input=data, capture_output=capture)
    if status is not None and result.returncode != status:
        if result.stderr:
            print(result.stderr[:1000], file=sys.stderr)
        raise RuntimeError(f"{args[0]} operation returned {result.returncode}, expected {status}")
    return result


def rehearse(temp, frontend_image, local_tls, broker_checks, rabbitmq_image):
    snapshot = temp / "backup"
    snapshot.mkdir()
    override = temp / "local.yml"
    ingress_address = "localhost" if local_tls else "http://localhost"
    ingress_port = 443 if local_tls else 80
    override.write_text(
        f"services:\n  frontend:\n    environment:\n      DOMAIN: {ingress_address}\n"
        f"    ports: !override\n      - '127.0.0.1:18991:{ingress_port}'\n",
        encoding="utf-8",
    )
    fixture = dict(line.split("=", 1) for line in
                   (PRODUCTION / ".env.example").read_text(encoding="utf-8").splitlines()
                   if line and not line.startswith("#"))
    for key in ("POSTGRES_PASSWORD", "POSTGRES_APP_PASSWORD", "RABBITMQ_PASSWORD",
                "NEO4J_PASSWORD", "JWT_SECRET_KEY", "PASSWORD_SALT", "DEFAULT_ADMIN_PASSWORD"):
        fixture[key] = secrets.token_hex(32)
    fixture.update(
        DOMAIN="localhost", BACKEND_IMAGE="personalized-learning-backend:corpus-release",
        FRONTEND_IMAGE=frontend_image,
        RABBITMQ_IMAGE=rabbitmq_image,
        POSTGRES_IMAGE="personalized-learning-postgres:pgvector-16.16",
        BACKUP_DIRECTORY=snapshot.as_posix(), DEFAULT_ADMIN_EMAIL="local-operator@example.org",
    )
    env_file = temp / ".env"
    env_file.write_text("".join(f"{key}={value}\n" for key, value in fixture.items()), encoding="utf-8")
    env_file.chmod(0o600)
    for key in fixture:
        os.environ.pop(key, None)
    os.environ.update(PRODUCTION_ENV_FILE=str(env_file),
                      PRODUCTION_APP_ENV_FILE=str(temp / "runtime.env"), COMPOSE_PROFILES="")
    for script in ("smoke.py", "publication-smoke.py", "restore-smoke.py"):
        shutil.copy(EVIDENCE / script, temp)

    name = "codex-pgrole-" + secrets.token_hex(4)
    source, target = f"{name}-source", f"{name}-restore"
    manifests = []
    for path in (PRODUCTION / "compose.backup.yml", override):
        manifests += ["-f", str(path)]

    def compose(project, *args, **kwargs):
        return run([*release.compose_args(env_file), "-p", project, *manifests, *args],
                   **kwargs)

    def query(project, statement, *, runtime=False, status=0):
        user = fixture["POSTGRES_APP_USER" if runtime else "POSTGRES_USER"]
        result = compose(project, "exec", "-T", "postgres", "psql", "-XAt", "-v", "ON_ERROR_STOP=1",
                         "-U", user, "-d", fixture["POSTGRES_DB"],
                         data=statement, capture=True, status=status)
        return (result.stderr if status else result.stdout).strip()

    def start(project):
        compose(project, "up", "-d", "--no-build", "--wait", "--wait-timeout", "200",
                "frontend", "assistant-worker", "path-worker", "neo4j")
        names = compose(project, "ps", "--all", "--services", capture=True).stdout.splitlines()
        assert "postgres-vector-init" in names
        assert not {"chroma", "chroma-bootstrap", "chroma-gateway", "redis"}.intersection(names)
        bolt_probe = """from neo4j import GraphDatabase
from common.config import get_settings
settings = get_settings()
with GraphDatabase.driver(settings.neo4j_uri,
                          auth=(settings.neo4j_username, settings.neo4j_password),
                          connection_timeout=5) as driver:
    records, _, _ = driver.execute_query("RETURN 1 AS ready", database_="neo4j")
    assert records[0]["ready"] == 1
"""
        compose(project, "exec", "-T", "agent-service", "python", "-", data=bolt_probe, capture=True)
        print("PASS authenticated Neo4j Bolt query from the packaged agent", flush=True)
        if local_tls:
            trusted_root = temp / "local-root.crt"
            for _ in range(10):
                result = compose(project, "cp", "frontend:/data/caddy/pki/authorities/local/root.crt",
                                 str(trusted_root), capture=True, status=None)
                if result.returncode == 0:
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Caddy did not create its local CA certificate.")
            origin = "https://localhost:18991"
            context = ssl.create_default_context(cafile=str(trusted_root))
            context.set_alpn_protocols(["h2"])
            with socket.create_connection(("localhost", 18991), timeout=10) as transport:
                with context.wrap_socket(transport, server_hostname="localhost") as tls:
                    assert tls.selected_alpn_protocol() == "h2"
            context.set_alpn_protocols(["http/1.1"])
            with urlopen(origin, context=context, timeout=10) as response:
                page = response.read()
            script = re.search(rb'src="(/assets/[^"]+\.js)"', page)
            assert script is not None, "Expected a compiled Vite entry script"
            request = Request(origin + script[1].decode("ascii"), headers={"Accept-Encoding": "zstd"})
            with urlopen(request, context=context, timeout=10) as response:
                assert response.headers.get("Content-Encoding") == "zstd"
                assert response.read(4) == b"\x28\xb5\x2f\xfd"
            print("PASS trusted HTTPS hostname, HTTP/2 negotiation and Zstandard asset", flush=True)
            os.environ.update(SMOKE_BASE_URL=origin, SMOKE_TLS_CA_FILE=str(trusted_root))

    print(f"Starting disposable Compose projects {source} and {target}", flush=True)
    try:
        compose(source, "run", "--rm", "migrate")
        if broker_checks:
            compose(source, "up", "-d", "--wait", "rabbitmq")
            compose(source, "run", "--rm", "--no-deps", "postgres-vector-init")
            broker_probe = (EVIDENCE / "rabbitmq-persistence-smoke.py").read_text(encoding="utf-8")
            compose(source, "run", "--rm", "--no-deps", "agent-service", "python", "-", "publish",
                    data=broker_probe)
            compose(source, "restart", "rabbitmq")
            compose(source, "up", "-d", "--wait", "rabbitmq")
            compose(source, "run", "--rm", "--no-deps", "agent-service", "python", "-", "consume",
                    data=broker_probe)
            recovery = (EVIDENCE / "worker-recovery.py").read_text(encoding="utf-8")
            compose(source, "run", "--rm", "--no-deps", "agent-service", "python", "-", data=recovery)
        compose(source, "run", "--rm", "admin-bootstrap")
        start(source)
        assert query(source, """
            SELECT current_user, rolsuper, rolcreaterole, rolcreatedb, rolreplication, rolbypassrls
            FROM pg_roles WHERE rolname = current_user;
        """, runtime=True) == "learning_runtime|f|f|f|f|f"

        for statement in ("CREATE TABLE public.runtime_must_not_create(id integer);",
                          "SELECT * FROM public.alembic_version;", "CREATE ROLE runtime_must_not_create;",
                          "DROP TABLE public.rag_vectors;"):
            error = query(source, statement, runtime=True, status=3)
            assert "permission denied" in error or "must be owner" in error, error

        future = query(source, """
            BEGIN;
            CREATE TABLE public.future_runtime_probe(id bigserial PRIMARY KEY);
            SET LOCAL ROLE learning_runtime;
            INSERT INTO public.future_runtime_probe DEFAULT VALUES RETURNING id;
            ROLLBACK;
        """)
        assert "INSERT 0 1" in future
        runtime_probe = """import os
from common.db.session import engine
from sqlalchemy import text
assert not any(os.environ.get(key) for key in ('POSTGRES_PASSWORD', 'PGPASSWORD', 'DEFAULT_ADMIN_PASSWORD'))
with engine.connect() as conn:
    assert conn.execute(text('SELECT current_user')).scalar_one() == 'learning_runtime'
"""
        for service in RUNTIME_SERVICES:
            compose(source, "exec", "-T", service, "python", "-c", runtime_probe, capture=True)
        print("PASS eight runtime services, four privilege denials and future table/sequence writes", flush=True)

        run([sys.executable, str(temp / "restore-smoke.py"), "seed"])
        task_id = compose(
            source, "exec", "-T", "-e", f"DEFAULT_ADMIN_USERNAME={fixture['DEFAULT_ADMIN_USERNAME']}",
            "agent-service", "python", "-", data=(EVIDENCE / "publication-seed.py").read_text(encoding="utf-8"),
            capture=True,
        ).stdout.strip()
        run([sys.executable, str(temp / "publication-smoke.py"), task_id])
        compose(source, "run", "--rm", "--no-deps", "postgres-vector-init")
        print("PASS initializer replay", flush=True)

        vector_probe = """from services.agent_service.app.services.rag import ChromaRetriever
retriever = ChromaRetriever()
probe = "TCP retransmits unacknowledged segments after its retransmission timer expires."
subject = {"subject": "pgrole_snapshot_probe"}
"""
        verify_vector = """
matches = retriever.retrieve_with_metadata(probe, 1, filters=subject, retrieval_mode="vector")
assert [row["id"] for row in matches] == ["pgrole-snapshot-vector"], matches
"""
        compose(source, "exec", "-T", "agent-service", "python", "-", data=(
            vector_probe + 'retriever.upsert_documents(["pgrole-snapshot-vector"], [probe], [subject])\n'
            + verify_vector
        ), capture=True)
        summary = """SELECT (SELECT version_num FROM alembic_version),
            (SELECT count(*) FROM users), (SELECT count(*) FROM rag_vectors);"""
        before = query(source, summary)
        assert int(before.split("|")[2]) >= 1
        compose(source, "run", "--rm", "--no-deps", "snapshot", "backup")
        compose(source, "stop", "frontend")
        compose(target, "up", "-d", "--wait", "postgres")
        assert query(target, "SELECT count(*) FROM pg_roles WHERE rolname='learning_runtime';") == "0"
        compose(target, "run", "--rm", "--no-deps", "snapshot", "restore-pgvector")
        assert query(target, summary) == before
        start(target)
        assert query(target, "SELECT count(*) FROM users;", runtime=True) == before.split("|")[1]
        run([sys.executable, str(temp / "restore-smoke.py"), "verify"])
        compose(target, "exec", "-T", "agent-service", "python", "-",
                data=vector_probe + verify_vector, capture=True)
        print(f"PASS recovery into empty project; migration|users|vector rows = {before}", flush=True)
    finally:
        for project in (target, source):
            compose(project, "--profile", "operations", "down", "--volumes", "--remove-orphans",
                    capture=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend-image", default="personalized-learning-frontend:release-candidate")
    parser.add_argument("--local-tls", action="store_true")
    parser.add_argument("--broker-checks", action="store_true")
    parser.add_argument("--rabbitmq-image", default="personalized-learning-rabbitmq:4.4.1-patched")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=REPO, prefix=".env.pgrole-smoke-") as directory:
        rehearse(Path(directory), args.frontend_image, args.local_tls, args.broker_checks,
                 args.rabbitmq_image)
