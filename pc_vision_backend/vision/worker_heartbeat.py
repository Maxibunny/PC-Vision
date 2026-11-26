"""Heartbeat for the OS-locked batch + pipeline worker (no DB connection)."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import threading
import time

from vision.worker_lock import default_lock_path

PROTOCOL = 2
MAX_AGE = 15


def heartbeat_path():
    return default_lock_path().with_name(".pcvision_worker_heartbeat.json")


def heartbeat_is_fresh(path=None, *, now=None):
    try:
        payload = json.loads(Path(path or heartbeat_path()).read_text(encoding="utf-8"))
        age = (time.time() if now is None else now) - payload["time"]
        return (payload["protocol"] == PROTOCOL and type(payload["pid"]) is int
                and payload["pid"] > 0 and 0 <= age <= MAX_AGE)
    except (OSError, ValueError, TypeError, KeyError):
        return False


@contextmanager
def worker_heartbeat(path=None):
    path = Path(path or heartbeat_path())
    temp = path.with_name(path.name + ".tmp")
    stop = threading.Event()

    def write():
        try:
            temp.write_text(json.dumps({"protocol": PROTOCOL, "pid": os.getpid(), "time": time.time()}),
                            encoding="utf-8")
            os.replace(temp, path)
        except OSError:
            # Transient file access on Windows should not stop image processing.
            pass

    def loop():
        while not stop.wait(3):
            write()

    write()
    thread = threading.Thread(target=loop, daemon=True, name="pcvision-heartbeat")
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join()
        for file in (path, temp):
            try:
                file.unlink(missing_ok=True)
            except OSError:
                pass
