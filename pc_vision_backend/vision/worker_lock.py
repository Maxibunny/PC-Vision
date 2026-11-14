"""Cross-platform, process-scoped lock for the *single* durable batch worker.

The lock is an OS advisory lock, not a stale PID file. A terminated process
releases it automatically. Never delete the lock file while a worker is active:
that could permit a second worker to lock a different inode on POSIX.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
from typing import Iterator, BinaryIO


class WorkerAlreadyRunning(RuntimeError):
    """Another worker owns the local batch queue."""


def default_lock_path() -> Path:
    return Path(__file__).resolve().parents[1] / ".pcvision_batch_worker.lock"


def _acquire(stream: BinaryIO) -> None:
    stream.seek(0)
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _release(stream: BinaryIO) -> None:
    stream.seek(0)
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


@contextmanager
def single_batch_worker(path: Path | None = None) -> Iterator[None]:
    """Allow exactly one worker on the same host and file system.

    The lock is obtained *before* requeue_interrupted_tasks(), so launching a
    second worker cannot reset tasks that the first one is processing.
    """
    location = Path(path) if path is not None else default_lock_path()
    location.parent.mkdir(parents=True, exist_ok=True)
    with location.open("a+b") as stream:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        try:
            _acquire(stream)
        except (OSError, BlockingIOError) as exc:
            raise WorkerAlreadyRunning(
                "Серверная очередь уже обслуживается другим worker. "
                "Закройте второе окно 03_START_BATCH_WORKER.cmd."
            ) from exc
        try:
            yield
        finally:
            _release(stream)
