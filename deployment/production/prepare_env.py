#!/usr/bin/env python3
"""Prepare a production env file without fabricating environment-specific values.

This helper does the safe, mechanical part of filling ``.env.production``:

* generates strong, distinct, URL-safe secrets for every credential field;
* keeps target-specific values (public domain, ACME contact, pinned image
  digests) as explicit placeholders unless the operator supplies them via CLI;
* runs a Docker-free field-level preflight using the same validation regexes as
  ``release.py`` and reports exactly which real values are still missing.

It never invents a domain, a registry digest or an operator contact. It writes
only a new file after the field-level checks pass. The full
gate (``release.py check``) still must be run on the target host with Docker.

Usage:
    python3 deployment/production/prepare_env.py \
        --domain learn.example.org \
        --acme-email ops@example.org \
        --backend-image 'registry.example.com/backend@sha256:<64 hex>' \
        --output .env.production.prepared
    # review, restrict (chmod 600), then install as .env.production on the host
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The authoritative template is deployment/production/.env.example. The root
# .env.production is an operator-owned, often stale copy; never use it as the
# generation source. See deployment/production/README.md.
SOURCE = HERE / ".env.example"
RELEASE = HERE / "release.py"

# Credential fields that must be strong, distinct URL-safe secrets.
SECRET_KEYS = (
    "POSTGRES_PASSWORD",
    "RABBITMQ_PASSWORD",
    "NEO4J_PASSWORD",
    "JWT_SECRET_KEY",
    "PASSWORD_SALT",
    "DEFAULT_ADMIN_PASSWORD",
    "POSTGRES_APP_PASSWORD",
)
REQUIRED_IMAGES = (
    "BACKEND_IMAGE", "FRONTEND_IMAGE", "POSTGRES_IMAGE", "RABBITMQ_IMAGE", "NEO4J_IMAGE",
)
LEGACY_IMAGES = ("REDIS_IMAGE", "CHROMA_IMAGE")
RELEASE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def load_release_module():
    spec = importlib.util.spec_from_file_location("release_guard", RELEASE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def parse_env(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8-sig").splitlines()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, help="Create a new env file after a successful preflight")
    parser.add_argument("--domain")
    parser.add_argument("--acme-email")
    parser.add_argument("--release-tag")
    parser.add_argument("--backend-image")
    parser.add_argument("--frontend-image")
    parser.add_argument("--postgres-image")
    parser.add_argument("--redis-image")
    parser.add_argument("--rabbitmq-image")
    parser.add_argument("--chroma-image")
    parser.add_argument("--neo4j-image")
    parser.add_argument("--legacy-chroma", action="store_true", help="Require Redis and Chroma image digests")
    parser.add_argument("--force-secrets", action="store_true",
                        help="Regenerate secrets even for non-placeholder values")
    args = parser.parse_args()

    if not args.source.is_file():
        parser.exit(2, f"Source env file not found: {args.source}\n")
    supplied = {
        "DOMAIN": args.domain, "ACME_EMAIL": args.acme_email,
        "RELEASE_TAG": args.release_tag, "BACKEND_IMAGE": args.backend_image,
        "FRONTEND_IMAGE": args.frontend_image, "POSTGRES_IMAGE": args.postgres_image,
        "REDIS_IMAGE": args.redis_image, "RABBITMQ_IMAGE": args.rabbitmq_image,
        "CHROMA_IMAGE": args.chroma_image, "NEO4J_IMAGE": args.neo4j_image,
    }

    for key, value in supplied.items():
        if value is not None and any(c.isspace() or c in "\x00$#\"'" for c in value):
            parser.exit(2, f"{key}: expected a literal value without whitespace or dotenv operators.\n")

    generated: list[str] = []
    out_lines: list[str] = []
    resolved: dict[str, str] = {}
    for line in parse_env(args.source):
        entry = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$", line)
        if not entry:
            out_lines.append(line)
            continue
        key, value = entry.groups()
        if key in resolved:
            parser.exit(2, f"{key}: duplicate assignment in source env file.\n")
        if key in SECRET_KEYS:
            if args.force_secrets or not value.strip() or value.strip().lower().startswith("replace-with-"):
                value = secrets.token_hex(32)
                generated.append(key)
                line = f"{key}={value}"
        elif key in supplied and supplied[key] is not None:
            value = supplied[key]
            line = f"{key}={value}"
        resolved[key] = value.strip()
        out_lines.append(line)

    for key, value in supplied.items():
        if key not in resolved and value is not None:
            resolved[key] = value
            out_lines.append(f"{key}={value}")
    for key in SECRET_KEYS:
        if key not in resolved:
            resolved[key] = secrets.token_hex(32)
            generated.append(key)
            out_lines.append(f"{key}={resolved[key]}")

    # Field-level preflight reusing release.py's own regexes (no Docker needed).
    rel = load_release_module()
    problems: list[str] = []
    for key in SECRET_KEYS:
        value = resolved.get(key, "")
        if not (rel.configured(value) and rel.URL_SAFE_SECRET.fullmatch(value)):
            problems.append(f"{key}: not a configured 32+ char URL-safe secret")
    if len({resolved.get(k) for k in SECRET_KEYS if resolved.get(k)}) != len(
        [k for k in SECRET_KEYS if resolved.get(k)]
    ):
        problems.append("secrets: all credential values must be distinct")
    domain = resolved.get("DOMAIN", "")
    if not rel.release_domain(domain):
        problems.append("DOMAIN: must be the public hostname selected for the deployment")
    email = resolved.get("ACME_EMAIL", "")
    local, _, domain_part = email.rpartition("@")
    if not re.fullmatch(r"[^@\s]+", local) or not rel.release_domain(domain_part):
        problems.append("ACME_EMAIL: must be a deployment contact address")
    release_id = resolved.get("RELEASE_TAG", "")
    if not rel.configured(release_id) or not RELEASE_ID.fullmatch(release_id):
        problems.append("RELEASE_TAG: provide an identifier for the reviewed source revision")
    for key in ("POSTGRES_DB", "POSTGRES_USER", "RABBITMQ_USER", "NEO4J_USERNAME"):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", resolved.get(key, "")):
            problems.append(f"{key}: provide a database or service account identifier")
    if resolved.get("JWT_ALGORITHM", "HS256") not in {"HS256", "HS384", "HS512"}:
        problems.append("JWT_ALGORITHM: must be HS256, HS384, or HS512")
    if not args.legacy_chroma:
        role = resolved.get("POSTGRES_APP_USER", "")
        if not rel.POSTGRES_ROLE.fullmatch(role) or role.startswith("pg_") or role == resolved.get("POSTGRES_USER"):
            problems.append("POSTGRES_APP_USER: provide a separate lowercase runtime role")

    required_images = REQUIRED_IMAGES + (LEGACY_IMAGES if args.legacy_chroma else ())
    for key in REQUIRED_IMAGES + LEGACY_IMAGES:
        value = resolved.get(key, "")
        if (key in required_images or value) and not rel.IMAGE.fullmatch(value):
            problems.append(f"{key}: use an image reference ending in @sha256:<digest>")

    print("== generated secrets ==")
    for key in generated:
        print(f"  {key}: <64 hex generated>")
    print("== preflight ==")
    if problems:
        print(f"  {len(problems)} item(s) still need real target values:")
        for p in problems:
            print(f"    - {p}")
    else:
        print("  all field-level checks passed; run release.py check on the target host")

    if problems:
        return 1
    if args.output:
        out_path = args.output if args.output.is_absolute() else HERE.parents[1] / args.output
        try:
            fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as output:
                output.write("\n".join(out_lines) + "\n")
        except FileExistsError:
            parser.exit(2, "Output file already exists. Choose a new path.\n")
        except OSError:
            parser.exit(2, "Could not write the new output file.\n")
        print(f"written: {out_path}")
    else:
        print("(no file written; pass --output to create a new file)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
