import json
import subprocess
import sys
from pathlib import Path

import pytest

import common.knowledge_lock as lock_module
from common.knowledge_lock import knowledge_write_lock


def test_lock_blocks_competing_writer_and_recovers_stale_owner(tmp_path: Path) -> None:
    with knowledge_write_lock(tmp_path):
        with pytest.raises(RuntimeError, match="already running"):
            with knowledge_write_lock(tmp_path):
                pass
    lock_path = tmp_path / ".cache" / "knowledge-write.lock"
    lock_path.write_text(json.dumps({"pid": 99999999, "token": "stale"}), encoding="utf-8")
    with knowledge_write_lock(tmp_path) as token:
        assert token != "stale"


def test_os_releases_lock_after_owner_process_dies(tmp_path: Path):
    code = "from pathlib import Path; from common.knowledge_lock import knowledge_write_lock; import time,sys\nwith knowledge_write_lock(Path(sys.argv[1])):\n print('locked', flush=True)\n time.sleep(60)"
    owner = subprocess.Popen([sys.executable, "-c", code, str(tmp_path)], stdout=subprocess.PIPE, text=True)
    try:
        assert owner.stdout.readline().strip() == "locked"
        with pytest.raises(RuntimeError):
            with knowledge_write_lock(tmp_path):
                pass
        owner.terminate(); owner.wait(timeout=10)
        with knowledge_write_lock(tmp_path):
            pass
    finally:
        if owner.poll() is None:
            owner.kill(); owner.wait(timeout=10)


def test_dead_owner_release_race_is_retried(tmp_path: Path, monkeypatch) -> None:
    """A killed owner whose pid is gone must not block the next writer.

    On Windows the kernel lock release can lag behind process termination, and
    a launcher can die before its real Python child closes the lock handle.
    As long as the recorded owner is provably dead, the acquirer must retry
    instead of raising immediately.
    """
    lock_path = tmp_path / ".cache" / "knowledge-write.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(
        json.dumps({"token": "dead-owner", "pid": 99999999}), encoding="utf-8"
    )

    calls = {"n": 0}
    real_try = lock_module._try_acquire

    def flaky_once(stream):
        calls["n"] += 1
        # First attempt hits the OS release race, then succeeds.
        if calls["n"] == 1:
            return False
        return real_try(stream)

    monkeypatch.setattr(lock_module, "_try_acquire", flaky_once)
    # The recorded pid is dead, so a retry is allowed.
    monkeypatch.setattr(lock_module, "_recorded_owner_alive", lambda _p: False)

    with knowledge_write_lock(tmp_path) as token:
        assert token != "dead-owner"
    assert calls["n"] >= 2


def test_live_owner_fails_fast_without_retry(tmp_path: Path, monkeypatch) -> None:
    """A genuinely live owner is a real concurrent writer: fail immediately."""
    lock_path = tmp_path / ".cache" / "knowledge-write.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(
        json.dumps({"token": "live-owner", "pid": 1}), encoding="utf-8"
    )

    calls = {"n": 0}

    def always_fail(_stream):
        calls["n"] += 1
        return False

    monkeypatch.setattr(lock_module, "_try_acquire", always_fail)
    monkeypatch.setattr(lock_module, "_recorded_owner_alive", lambda _p: True)

    with pytest.raises(RuntimeError, match="already running"):
        with knowledge_write_lock(tmp_path):
            pass
    assert calls["n"] == 1  # no retry for a live owner
