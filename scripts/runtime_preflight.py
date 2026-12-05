"""Read-only preflight check for the local runtime database.

Run before starting services so a stale packaging snapshot cannot boot as if it
were the demo runtime: the UI opens, a few rows exist, but classrooms and the
model ledger are empty and every teaching workflow silently fails.

Exit codes: 0 = usable, 1 = rejected, 2 = invalid input/environment.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
from urllib.parse import unquote

REQUIRED_TABLES = ("users", "classrooms", "resources", "learning_paths", "model_calls", "assistant_tasks")
DEMO_NONEMPTY_TABLES = ("users", "classrooms", "resources", "model_calls")
LEGACY_DATABASE_NAME = "learning_system.db"
DEFAULT_RUNTIME_RELATIVE = "artifacts/local-start-20261019/runtime.sqlite"


def parse_sqlite_path(database_url: str) -> Path:
    """Return the filesystem path encoded in a SQLAlchemy sqlite URL."""
    url = (database_url or "").strip()
    if not url:
        raise ValueError("DATABASE_URL is empty")
    if not url.startswith(("sqlite:///", "sqlite+pysqlite:///")):
        raise ValueError(f"DATABASE_URL is not a sqlite URL: {url.split(':', 1)[0]}://...")
    raw = unquote(url.split("///", 1)[1])
    if not raw or raw == ":memory:":
        raise ValueError("DATABASE_URL has no usable file path")
    return Path(raw).expanduser().resolve()


def check_database(database_url: str, strict_demo: bool = True, expect_path: Path | None = None) -> dict:
    """Inspect the configured database without writing to it."""
    result: dict = {
        "ok": False,
        "reason": "",
        "database": "",
        "strict_demo": strict_demo,
        "counts": {},
        "missing_tables": [],
        "empty_tables": [],
    }
    try:
        database = parse_sqlite_path(database_url)
    except ValueError as exc:
        result["reason"] = str(exc)
        return result
    result["database"] = str(database)

    if expect_path is not None and database != expect_path.expanduser().resolve():
        result["reason"] = (
            f"DATABASE_URL points to {database}, expected {expect_path.resolve()}"
        )
        return result
    if not database.exists():
        result["reason"] = f"Database file does not exist: {database}"
        return result

    connection = sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True)
    try:
        present = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        result["missing_tables"] = [name for name in REQUIRED_TABLES if name not in present]
        if result["missing_tables"]:
            result["reason"] = "Missing tables: " + ", ".join(result["missing_tables"])
            return result

        for name in REQUIRED_TABLES:
            result["counts"][name] = int(connection.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0])

        if strict_demo:
            result["empty_tables"] = [
                name for name in DEMO_NONEMPTY_TABLES if result["counts"][name] == 0
            ]
            if result["empty_tables"]:
                result["reason"] = (
                    "Demo tables are empty: " + ", ".join(result["empty_tables"])
                )
                if database.name == LEGACY_DATABASE_NAME:
                    result["reason"] += (
                        "; this is the packaging snapshot, set DATABASE_URL to "
                        + DEFAULT_RUNTIME_RELATIVE
                    )
                return result
    except sqlite3.DatabaseError as exc:
        result["reason"] = f"Database is unreadable: {exc}"
        return result
    finally:
        connection.close()

    result["ok"] = True
    result["reason"] = "runtime database is usable"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        default=os.getenv("DATABASE_URL", ""),
        help="SQLAlchemy sqlite URL (defaults to DATABASE_URL)",
    )
    parser.add_argument(
        "--expect-path",
        help="Require the URL to resolve to this exact database file",
    )
    parser.add_argument(
        "--allow-empty-demo",
        action="store_true",
        help="Skip the non-empty demo-table assertions (fresh install only)",
    )
    args = parser.parse_args(argv)

    expect = Path(args.expect_path).resolve() if args.expect_path else None
    result = check_database(
        args.database_url,
        strict_demo=not args.allow_empty_demo,
        expect_path=expect,
    )
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
