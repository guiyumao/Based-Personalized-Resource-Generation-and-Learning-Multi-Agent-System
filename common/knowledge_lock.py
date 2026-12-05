"""A small cross-process lock for corpus and Chroma mutations."""

from __future__ import annotations

import json
import os
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        ctypes.windll.kernel32.CloseHandle(handle)
        return True
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


# A kernel advisory lock is released by the OS when its owning process dies,
# but on Windows that release is not always instantly visible to a competing
# acquire.  A launcher can also die while the real Python child that held the
# lock is still unwinding.  Retry *only* while the recorded owner is provably
# dead; a live owner is a genuine concurrent writer and must fail fast.
_STALE_OWNER_RETRY_SECONDS = 2.0
_STALE_OWNER_RETRY_INTERVAL = 0.05


def _recorded_owner_alive(lock_path: Path) -> bool:
    """Best-effort read of the lock owner's pid; unknown owners count as alive.

    Treating an unreadable/unknown owner as alive is deliberate: if we cannot
    prove the holder is gone, we must not break mutual exclusion.  Only a
    positive proof of death (a recorded pid that is no longer running) allows
    the short release-race retry below.
    """
    try:
        record = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return True
    pid = record.get("pid")
    if not isinstance(pid, int) or pid <= 0:
        return True
    return _pid_alive(pid)


def _try_acquire(stream) -> bool:
    stream.seek(8192)
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


@contextmanager
def knowledge_write_lock(root: Path, *, inherited_token: str = "") -> Iterator[str]:
    lock_path = root / ".cache" / "knowledge-write.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if inherited_token:
        try:
            current = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            current = {}
        if current.get("token") != inherited_token:
            raise RuntimeError("Knowledge write lock ownership could not be verified")
        yield inherited_token
        return

    token = uuid.uuid4().hex
    payload = json.dumps({"token": token, "pid": os.getpid(), "created_at": time.time()})
    # Keep a stable inode. Unlinking a stale lock can let two recoverers each
    # acquire a different file; kernel locks also release on process death.
    stream = open(lock_path, "a+b")
    try:
        acquired = _try_acquire(stream)
        if not acquired:
            # Only retry when the recorded owner is provably dead.  This covers
            # the Windows release race after a launcher/child process is killed
            # without weakening exclusion against a live concurrent writer.
            deadline = time.monotonic() + _STALE_OWNER_RETRY_SECONDS
            while not acquired and time.monotonic() < deadline:
                if _recorded_owner_alive(lock_path):
                    raise RuntimeError("Another knowledge-base write is already running")
                time.sleep(_STALE_OWNER_RETRY_INTERVAL)
                acquired = _try_acquire(stream)
            if not acquired:
                raise RuntimeError("Another knowledge-base write is already running")
        stream.seek(0)
        stream.truncate()
        stream.write(payload.encode("utf-8"))
        stream.flush()
        yield token
    finally:
        stream.close()
