"""Back up the SakuraFrp SQLite database and its private homework originals."""

from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile


DATABASE = "learning_system.db"
HOMEWORK = "homework-files"
KEY_PATTERN = re.compile(r"[a-f0-9]{32}\.[a-z0-9]+")


def open_read_only(path: Path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)


def digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def inspect_database(database: Path):
    with closing(open_read_only(database)) as connection:
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed.")
        revisions = connection.execute("SELECT version_num FROM alembic_version").fetchall()
        if len(revisions) != 1:
            raise ValueError("The snapshot must record exactly one schema revision.")
        files = connection.execute(
            "SELECT storage_key, size_bytes, sha256 FROM homework_attachments ORDER BY id"
        ).fetchall()
    if any(not KEY_PATTERN.fullmatch(key) for key, _, _ in files):
        raise ValueError("The database contains an invalid homework storage key.")
    return revisions[0][0], files


def inspect_snapshot(snapshot: Path) -> dict:
    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    revision, files = inspect_database(snapshot / DATABASE)
    expected = {DATABASE: digest(snapshot / DATABASE)}
    for key, size, sha in files:
        original = snapshot / HOMEWORK / key
        if original.is_symlink() or original.stat().st_size != size or digest(original) != sha:
            raise ValueError("A homework original does not match its database record.")
        expected[f"{HOMEWORK}/{key}"] = sha
    checked = {"schema": revision, "files": expected}
    if manifest != checked:
        raise ValueError("The snapshot manifest does not match the database and originals.")
    return checked


def backup(database: Path, homework: Path, destination: Path) -> Path:
    if not destination.is_dir():
        raise ValueError("Create a private destination directory before taking a backup.")
    destination = destination.resolve()
    homework = homework.resolve()
    backup_name = "sakurafrp-db-homework-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    final = destination / backup_name
    with tempfile.TemporaryDirectory(prefix=".pending-", dir=destination) as stage:
        pending = Path(stage) / backup_name
        pending.mkdir(mode=0o700)
        copied_db = pending / DATABASE
        with closing(open_read_only(database)) as source, closing(sqlite3.connect(copied_db)) as copy:
            source.backup(copy, pages=256)
            copy.execute("PRAGMA journal_mode=DELETE")
        revision, files = inspect_database(copied_db)
        (pending / HOMEWORK).mkdir()
        manifest = {DATABASE: digest(copied_db)}
        for key, size, sha in files:
            original = (homework / key).resolve()
            if not original.is_relative_to(homework) or not original.is_file():
                raise ValueError("A homework original referenced by the snapshot is unavailable.")
            target = pending / HOMEWORK / key
            shutil.copyfile(original, target)
            if target.stat().st_size != size or digest(target) != sha:
                raise ValueError("A copied homework original does not match its database record.")
            manifest[f"{HOMEWORK}/{key}"] = sha
        content = {"schema": revision, "files": manifest}
        (pending / "manifest.json").write_text(
            json.dumps(content, indent=2) + "\n", encoding="utf-8"
        )
        if final.exists():
            raise FileExistsError("Snapshot destination already exists.")
        pending.rename(final)
    return final


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    writer = commands.add_parser("backup", help="Create a snapshot in a private directory.")
    writer.add_argument("--database", required=True, type=Path)
    writer.add_argument("--homework-root", required=True, type=Path)
    writer.add_argument("--backup-root", required=True, type=Path)
    verifier = commands.add_parser("verify", help="Check a copied snapshot before using it.")
    verifier.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "backup":
            print(backup(args.database, args.homework_root, args.backup_root))
        else:
            result = inspect_snapshot(args.snapshot)
            print(f"Snapshot verified: schema {result['schema']}, {len(result['files']) - 1} homework files.")
    except (OSError, TypeError, ValueError, sqlite3.Error) as exc:
        parser.exit(2, f"Snapshot failed: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
