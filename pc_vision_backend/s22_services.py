"""Windows local service launcher. No guessed readiness; no taskkill.

Use the existing venv. Start only when the configured port is free. All services
run in their own console with visible output. 'status' does not launch services.
"""
import argparse
import asyncio
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler

from vision.worker_heartbeat import heartbeat_is_fresh
from vision.worker_lock import single_batch_worker, WorkerAlreadyRunning

BACKEND = Path(__file__).resolve().parent
DJANGO_URL = "http://127.0.0.1:8000"
MCP_URL = "http://127.0.0.1:8765/mcp"
HTTP = build_opener(ProxyHandler({}))


def json_get(url):
    try:
        with HTTP.open(url, timeout=2) as response:
            data = json.loads(response.read(2_000_000))
            return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def tcp_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def worker_status():
    try:
        with single_batch_worker():
            return "STOPPED"
    except WorkerAlreadyRunning:
        return "READY" if heartbeat_is_fresh() else "LOCKED_WITHOUT_S23_HEARTBEAT"
    except OSError:
        return "LOCK_CHECK_FAILED"


def django_ready():
    data = json_get(DJANGO_URL + "/api/pipeline/health/") or {}
    return data.get("status") == "ok" and data.get("pipeline_protocol") == 2 and data.get("mcp_pipeline") is True


async def _mcp_probe():
    from pcvision_mcp.client import PCVisionMCPClient
    from vision.core.registry import REGISTRY
    tools = await asyncio.wait_for(PCVisionMCPClient(MCP_URL).list_tools(), timeout=8)
    names = {t["name"] for t in tools}
    expected = {f"cv_{method}" for method in REGISTRY}
    utilities = {"ingest_image", "get_result_image", "apply_cv_method"}
    missing = sorted((expected | utilities) - names)
    ingest = next((t for t in tools if t["name"] == "ingest_image"), {})
    if "pipeline" not in ingest.get("input_schema", {}).get("properties", {}):
        missing.append("ingest_image.pipeline (S25)")
    print(json.dumps({"ready": not missing, "tool_count": len(names), "missing": missing}))
    return 0 if not missing else 1


def mcp_ready():
    if not tcp_open(8765):
        return False
    try:
        result = subprocess.run([sys.executable, str(__file__), "mcp-probe"], cwd=BACKEND,
                                capture_output=True, timeout=14, check=False)
        if result.returncode:
            return False
        return json.loads(result.stdout.decode("utf-8").splitlines()[-1]).get("ready") is True
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return False


def spawn(args):
    return subprocess.Popen(args, cwd=BACKEND,
                            creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), close_fds=True)


def wait_ready(check, seconds=45, child=None):
    end = time.monotonic() + seconds
    while True:
        if check():
            return True
        if (child is not None and child.poll() is not None) or time.monotonic() >= end:
            return False
        time.sleep(1)


def ensure(check, port, args, start):
    if check():
        return "READY"
    if tcp_open(port):
        # Allow an existing service to finish its startup; never start on an occupied port.
        return "READY" if start and wait_ready(check, 15) else "PORT_OCCUPIED_NOT_READY"
    if not start:
        return "STOPPED"
    child = spawn(args)
    return "READY" if wait_ready(check, child=child) else "STARTED_NOT_READY"


def ollama_status(config, *, start=False):
    from vision.ai.ollama_start import find_ollama
    from urllib.parse import urlsplit
    port = urlsplit(config.base_url).port or 80

    def tags():
        data = json_get(config.base_url + "/api/tags") or {}
        models = data.get("models")
        return models if isinstance(models, list) else None

    models = tags()
    if models is None and start and not tcp_open(port):
        exe = find_ollama()
        if not exe:
            return "CLI_NOT_FOUND"
        # 'serve' must listen at the same local address that Django uses.
        env = os.environ.copy()
        env["OLLAMA_HOST"] = f"127.0.0.1:{port}"
        child = subprocess.Popen([exe, "serve"], cwd=BACKEND, env=env,
                                 creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), close_fds=True)
        wait_ready(lambda: tags() is not None, child=child)
        models = tags()
    if models is None:
        return "PORT_OCCUPIED_NOT_READY" if tcp_open(port) else "STOPPED"
    if not any(isinstance(m, dict) and m.get("name") == config.model for m in models):
        # Do not silently initiate a large model download.
        print(f"[Ollama] Missing model: {config.model}. Run 10_START_OLLAMA.cmd.")
        return "MODEL_MISSING"
    return "READY"


def manage(*args):
    try:
        result = subprocess.run([sys.executable, "manage.py", *args], cwd=BACKEND,
                                timeout=120, check=False)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def run(start):
    # Match the same model environment as the running Django code.
    from vision.ai.adapter import ModelConfig
    config = ModelConfig.from_environment()
    if start and not manage("check"):
        print("[Django] Configuration check failed.")
        return 1
    if start and not manage("migrate", "--check"):
        if tcp_open(8000) or worker_status() != "STOPPED":
            print("[DB] Pending migrations. Stop existing Django/worker first, then retry.")
            return 1
        if not manage("migrate", "--noinput"):
            print("[DB] Migration failed.")
            return 1
    statuses = {}
    statuses["database"] = "READY" if manage("migrate", "--check") else "MIGRATIONS_PENDING_OR_DB_ERROR"
    if statuses["database"] != "READY" and start:
        print(statuses)
        return 1
    statuses["django"] = ensure(django_ready, 8000,
        [sys.executable, "manage.py", "runserver", "127.0.0.1:8000", "--noreload"], start)
    statuses["mcp"] = ensure(mcp_ready, 8765,
        [sys.executable, "-m", "pcvision_mcp.server", "--port", "8765"], start)
    statuses["ollama"] = ollama_status(config, start=start)
    state = worker_status()
    if start and state == "STOPPED" and statuses["database"] == "READY":
        child = spawn([sys.executable, "manage.py", "run_batch_worker"])
        wait_ready(lambda: worker_status() == "READY", 20, child)
        state = worker_status()
    statuses["worker"] = state
    for name, status in statuses.items():
        print(f"[{name}] {status}")
    if state == "LOCKED_WITHOUT_S23_HEARTBEAT":
        print("Stop the old worker using Ctrl+C, then start again. Never delete its lock file.")
    print("READY checks service availability only; use the audit for an actual AI execution test.")
    return 0 if all(status == "READY" for status in statuses.values()) else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["start", "status", "mcp-probe"], nargs="?", default="start")
    args = parser.parse_args()
    try:
        if args.action == "mcp-probe":
            return asyncio.run(_mcp_probe())
        if args.action == "start" and os.name != "nt":
            print("The unified launcher is intended for Windows.")
            return 1
        return run(args.action == "start")
    except Exception as exc:
        print(f"[PC Vision] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
