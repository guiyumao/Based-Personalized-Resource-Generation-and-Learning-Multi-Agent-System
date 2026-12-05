"""Tests for the read-only runtime database preflight gate."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from scripts.runtime_preflight import (
    DEFAULT_RUNTIME_RELATIVE,
    LEGACY_DATABASE_NAME,
    check_database,
    parse_sqlite_path,
)


def _url(path: Path) -> str:
    return "sqlite+pysqlite:///" + path.as_posix()


def _make_db(path: Path, rows: int = 1) -> None:
    connection = sqlite3.connect(path)
    try:
        for table in (
            "users",
            "classrooms",
            "resources",
            "learning_paths",
            "model_calls",
            "assistant_tasks",
        ):
            connection.execute(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY)")
            if rows:
                connection.executemany(f"INSERT INTO {table} (id) VALUES (?)", [(i,) for i in range(rows)])
        connection.commit()
    finally:
        connection.close()


def test_parse_sqlite_path_accepts_windows_style_url() -> None:
    assert parse_sqlite_path("sqlite+pysqlite:///C:/tmp/runtime.sqlite") == Path("C:/tmp/runtime.sqlite").resolve()


def test_parse_sqlite_path_rejects_non_sqlite_url() -> None:
    with pytest.raises(ValueError, match="not a sqlite URL"):
        parse_sqlite_path("postgresql+psycopg://user:pw@host/db")


def test_parse_sqlite_path_rejects_empty_url() -> None:
    with pytest.raises(ValueError, match="empty"):
        parse_sqlite_path("")


def test_valid_demo_database_passes(tmp_path: Path) -> None:
    db = tmp_path / "runtime.sqlite"
    _make_db(db)
    result = check_database(_url(db))
    assert result["ok"] is True
    assert result["counts"]["classrooms"] == 1


def test_stale_packaging_snapshot_is_rejected(tmp_path: Path) -> None:
    db = tmp_path / LEGACY_DATABASE_NAME
    connection = sqlite3.connect(db)
    try:
        for table in ("users", "classrooms", "resources", "learning_paths", "model_calls", "assistant_tasks"):
            connection.execute(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY)")
        connection.execute("INSERT INTO users (id) VALUES (1)")
        connection.commit()
    finally:
        connection.close()

    result = check_database(_url(db))
    assert result["ok"] is False
    assert "classrooms" in result["reason"]
    assert DEFAULT_RUNTIME_RELATIVE in result["reason"]


def test_missing_tables_are_reported(tmp_path: Path) -> None:
    db = tmp_path / "partial.sqlite"
    connection = sqlite3.connect(db)
    connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
    connection.commit()
    connection.close()

    result = check_database(_url(db))
    assert result["ok"] is False
    assert "model_calls" in result["missing_tables"]


def test_expect_path_mismatch_is_rejected(tmp_path: Path) -> None:
    actual = tmp_path / "actual.sqlite"
    expected = tmp_path / "expected.sqlite"
    _make_db(actual)
    result = check_database(_url(actual), expect_path=expected)
    assert result["ok"] is False
    assert "expected" in result["reason"]


def test_allow_empty_mode_accepts_schema_only_database(tmp_path: Path) -> None:
    db = tmp_path / "fresh.sqlite"
    _make_db(db, rows=0)
    assert check_database(_url(db), strict_demo=False)["ok"] is True


def test_missing_file_is_rejected(tmp_path: Path) -> None:
    result = check_database(_url(tmp_path / "absent.sqlite"))
    assert result["ok"] is False
    assert "does not exist" in result["reason"]


def test_real_project_runtime_database_is_usable() -> None:
    root = Path(__file__).resolve().parents[2]
    runtime = root / DEFAULT_RUNTIME_RELATIVE
    if not runtime.exists():
        pytest.skip("local demo runtime database is not shipped in this checkout")
    result = check_database(_url(runtime))
    assert result["ok"] is True, result["reason"]
    assert result["counts"]["model_calls"] > 0
    assert result["counts"]["classrooms"] > 0
