#!/usr/bin/env python3
"""Validate the resolved production Compose configuration before release operations."""

import argparse
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path


MANIFEST = Path(__file__).with_name("compose.yml").resolve()
DEFAULT_ENV = MANIFEST.parents[2] / ".env.production"
IMAGE = re.compile(r"[^@\s]+@sha256:[a-f0-9]{64}")
DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
URL_SAFE_SECRET = re.compile(r"[A-Za-z0-9_-]{32,}")
POSTGRES_ROLE = re.compile(r"[a-z][a-z0-9_]{0,62}")
RUNTIME_SERVICES = (
    "user-service", "agent-service", "resource-service", "evaluation-service",
    "teacher-service", "system-service", "assistant-worker", "path-worker",
)
RESERVED_DOMAINS = {"example.com", "example.net", "example.org", "localhost"}
RESERVED_SUFFIXES = {"local", "localhost", "example", "test", "invalid"}


def compose_args(path, *, legacy_chroma=False):
    args = ["docker", "compose", "--env-file", str(path), "-f", str(MANIFEST)]
    if not legacy_chroma:
        args.extend(("-f", str(MANIFEST.with_name("compose.pgvector.yml"))))
    return args


def configured(value):
    return bool(value and value.strip() and not value.lower().startswith("replace-with-"))


def release_domain(value):
    name = value.lower()
    labels = name.split(".")
    return (
        len(name) <= 253
        and len(labels) > 1
        and all(DNS_LABEL.fullmatch(label) for label in labels)
        and not labels[-1].isdigit()
        and labels[-1] not in RESERVED_SUFFIXES
        and not any(name == domain or name.endswith("." + domain) for domain in RESERVED_DOMAINS)
    )


def validate(services, bootstrap, *, legacy_chroma=False):
    errors = []
    for service, config in services.items():
        if not IMAGE.fullmatch(config.get("image", "")):
            errors.append(f"{service}: use an image reference ending in @sha256:<digest>.")

    frontend = services["frontend"]["environment"]
    if not release_domain(frontend.get("DOMAIN", "")):
        errors.append("DOMAIN must be the public hostname selected for this deployment.")
    email = frontend.get("ACME_EMAIL", "")
    local, _, domain = email.rpartition("@")
    if not re.fullmatch(r"[^@\s]+", local) or not release_domain(domain):
        errors.append("ACME_EMAIL must be a real contact address.")

    app = services["user-service"]["environment"]
    _, _, neo4j_password = services["neo4j"]["environment"]["NEO4J_AUTH"].partition("/")
    credentials = {
        "POSTGRES_PASSWORD": services["postgres"]["environment"].get("POSTGRES_PASSWORD", ""),
        "RABBITMQ_PASSWORD": services["rabbitmq"]["environment"].get("RABBITMQ_DEFAULT_PASS", ""),
        "NEO4J_PASSWORD": neo4j_password,
        "JWT_SECRET_KEY": app.get("JWT_SECRET_KEY", ""),
        "PASSWORD_SALT": app.get("PASSWORD_SALT", ""),
    }
    for key, value in credentials.items():
        if not configured(value) or not URL_SAFE_SECRET.fullmatch(value):
            errors.append(f"{key} must contain at least 32 URL-safe characters.")
    if app.get("JWT_ALGORITHM", "HS256") not in {"HS256", "HS384", "HS512"}:
        errors.append("JWT_ALGORITHM must be HS256, HS384, or HS512.")
    admin_password = services["admin-bootstrap"]["environment"].get("DEFAULT_ADMIN_PASSWORD", "")
    if admin_password or bootstrap:
        credentials["DEFAULT_ADMIN_PASSWORD"] = admin_password
        if not configured(admin_password) or len(admin_password) < 16:
            errors.append("DEFAULT_ADMIN_PASSWORD must contain at least 16 characters for bootstrap.")
    if not legacy_chroma and (
        "postgres-vector-init" not in services
        or {"chroma", "chroma-bootstrap", "chroma-gateway", "redis"}.intersection(services)
    ):
        errors.append("The default release requires pgvector and excludes legacy Chroma and Redis services.")
    elif not legacy_chroma:
        initializer = services["postgres-vector-init"]["environment"]
        username = initializer.get("POSTGRES_APP_USER", "")
        password = initializer.get("POSTGRES_APP_PASSWORD", "")
        credentials["POSTGRES_APP_PASSWORD"] = password
        database = services["postgres"]["environment"]
        if (not POSTGRES_ROLE.fullmatch(username) or username.startswith("pg_")
                or username == database.get("POSTGRES_USER")):
            errors.append("POSTGRES_APP_USER must be a separate PostgreSQL role using lowercase ASCII.")
        if not configured(password) or not URL_SAFE_SECRET.fullmatch(password):
            errors.append("POSTGRES_APP_PASSWORD must contain at least 32 URL-safe characters.")
        restricted_keys = {"POSTGRES_PASSWORD", "PGPASSWORD", "DEFAULT_ADMIN_PASSWORD"}
        restricted_values = [value for value in (credentials["POSTGRES_PASSWORD"], admin_password) if value]
        for service in RUNTIME_SERVICES:
            runtime = services[service]["environment"]
            if runtime.get("CHROMA_MODE") != "postgres":
                errors.append(f"{service}: the default release requires PostgreSQL vector storage.")
            if any(runtime.get(key) for key in restricted_keys) or any(
                secret in value for value in runtime.values() if isinstance(value, str)
                for secret in restricted_values
            ):
                errors.append(f"{service}: remove administrative credentials from the runtime env file.")
    present = [value for value in credentials.values() if configured(value)]
    if len(set(present)) != len(present):
        errors.append("Use a separate value for each deployment password, JWT secret and salt.")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "migrate", "admin-bootstrap", "up"))
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    vectors = parser.add_mutually_exclusive_group()
    vectors.add_argument("--vector-postgres", action="store_true", help="Use pgvector (the default)")
    vectors.add_argument("--legacy-chroma", action="store_true", help="Use the legacy Chroma topology")
    args = parser.parse_args()
    path = args.env_file.resolve()
    if not path.is_file():
        parser.exit(2, "Production env file is missing.\n")
    if os.name == "posix" and stat.S_IMODE(path.stat().st_mode) & 0o077:
        parser.exit(2, "Restrict the production env file to its owner (chmod 600).\n")

    compose = compose_args(path, legacy_chroma=args.legacy_chroma)
    env = dict(os.environ, PRODUCTION_ENV_FILE=str(path), COMPOSE_PROFILES="")
    try:
        # Resolved Compose output contains credentials. Keep it in memory and
        # never echo Compose's config stdout or stderr.
        result = subprocess.run(
            [*compose, "--profile", "operations", "config", "--format", "json"],
            env=env, capture_output=True, text=True, encoding="utf-8", check=True,
        )
        resolved = json.loads(result.stdout)
        errors = validate(
            resolved["services"], args.command == "admin-bootstrap", legacy_chroma=args.legacy_chroma
        )
        if not errors and args.command == "up" and not args.legacy_chroma:
            legacy = subprocess.run(
                ["docker", "ps", "--all", "--quiet",
                 "--filter", f'label=com.docker.compose.project={resolved["name"]}',
                 "--filter", "label=com.docker.compose.service=chroma"],
                env=env, capture_output=True, text=True, encoding="utf-8", check=True,
            )
            if legacy.stdout.strip():
                errors.append("This Compose project has a legacy Chroma container. "
                              "Follow the documented index migration before starting pgvector.")
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError):
        parser.exit(2, "Unable to resolve production Compose settings. Check Docker Compose and the env file.\n")
    if errors:
        parser.exit(2, "\n".join(errors) + "\n")

    print("Production configuration checks passed.", flush=True)
    if args.command == "check":
        return 0
    if args.command in {"up", "admin-bootstrap"}:
        # Use the migration image and its operator connection. Application roles
        # intentionally cannot read alembic_version.
        schema_command = [
            *compose, "run", "--rm", "-T", "--env", "PGCONNECT_TIMEOUT=10",
            "migrate", "python", "-m", "alembic", "current", "--check-heads",
        ]
        try:
            schema_check = subprocess.run(schema_command, env=env, capture_output=True)
        except OSError:
            schema_check = None
        if schema_check is None or schema_check.returncode != 0:
            parser.exit(
                2,
                "Could not confirm that PostgreSQL matches the selected backend image's Alembic heads. "
                "Verify database connectivity and the migration state before retrying.\n",
            )
        print("Database migration check passed.", flush=True)
    if args.command == "up":
        return subprocess.call([*compose, "up", "-d", "--no-build", "--wait"], env=env)
    return subprocess.call([*compose, "run", "--rm", args.command], env=env)


if __name__ == "__main__":
    sys.exit(main())
