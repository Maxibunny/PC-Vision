"""One-click Windows startup / health check for the local Ollama model.

No Django/MCP processes are launched here. All communication stays on localhost.
The downloaded model is only loaded into memory when a request needs it.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib import error, request

from .adapter import ModelConfig, ModelFailure


def find_ollama() -> str | None:
    """Use the same CLI Windows exposes, with a fallback for a fresh PATH."""
    executable = shutil.which("ollama")
    if executable:
        return executable
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        default_exe = Path(local_app_data) / "Programs" / "Ollama" / "ollama.exe"
        if default_exe.is_file():
            return str(default_exe)
    return None


def installed_models(base_url: str, *, timeout: float = 2.0) -> set[str] | None:
    """Return None when the HTTP service is unavailable, never a guessed status."""
    try:
        with request.urlopen(base_url.rstrip("/") + "/api/tags", timeout=timeout) as response:
            if response.status != 200:
                return None
            payload = json.loads(response.read(2_000_000).decode("utf-8"))
    except (error.URLError, TimeoutError, OSError, ValueError, UnicodeError):
        return None
    models = payload.get("models") if isinstance(payload, dict) else None
    if not isinstance(models, list):
        return None
    return {item["name"] for item in models
            if isinstance(item, dict) and isinstance(item.get("name"), str)}


def ensure_running(exe: str, base_url: str, *, checks: int = 35, interval: float = 0.7) -> set[str] | None:
    models = installed_models(base_url)
    if models is not None:
        print("[PC Vision AI] Ollama HTTP service is already running.", flush=True)
        return models

    # Windows desktop app sometimes starts in the background shortly after login.
    for _ in range(3):
        time.sleep(interval)
        models = installed_models(base_url)
        if models is not None:
            print("[PC Vision AI] Ollama background service is ready.", flush=True)
            return models

    print("[PC Vision AI] Starting 'ollama serve' in a separate console...", flush=True)
    try:
        subprocess.Popen([exe, "serve"],
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
                         close_fds=True)
    except OSError as exc:
        print(f"[PC Vision AI] Could not start Ollama: {exc}", file=sys.stderr)
        return None

    for _ in range(checks):
        models = installed_models(base_url)
        if models is not None:
            print("[PC Vision AI] Ollama HTTP service is ready.", flush=True)
            return models
        time.sleep(interval)
    print("[PC Vision AI] Ollama HTTP service did not become available. Check the new server window.",
          file=sys.stderr)
    return None


def run() -> int:
    try:
        config = ModelConfig.from_environment()
    except ModelFailure as exc:
        print(f"[PC Vision AI] {exc.user_message}", file=sys.stderr)
        return 1
    exe = find_ollama()
    if not exe:
        print("[PC Vision AI] Ollama is not installed / not found in PATH.", file=sys.stderr)
        print("[PC Vision AI] Download: https://ollama.com/download/windows", file=sys.stderr)
        return 1
    print(f"[PC Vision AI] Executable: {exe}")
    print(f"[PC Vision AI] Local API: {config.base_url}")
    print(f"[PC Vision AI] Required model: {config.model}")
    models = ensure_running(exe, config.base_url)
    if models is None:
        return 1
    if config.model not in models:
        print(f"[PC Vision AI] Model not installed; downloading: {config.model}", flush=True)
        print("[PC Vision AI] Initial download requires Internet and disk space.", flush=True)
        try:
            completed = subprocess.run([exe, "pull", config.model], check=False)
        except OSError as exc:
            print(f"[PC Vision AI] Could not download model: {exc}", file=sys.stderr)
            return 1
        if completed.returncode != 0:
            print("[PC Vision AI] Download failed. Check Internet access and disk space.", file=sys.stderr)
            return 1
        models = installed_models(config.base_url)
        if models is None or config.model not in models:
            print("[PC Vision AI] Ollama did not confirm the downloaded model.", file=sys.stderr)
            return 1
    else:
        print("[PC Vision AI] Required model is already installed.")
    print("[PC Vision AI] READY. Start Django and MCP separately as usual.")
    print("[PC Vision AI] Model weights are loaded on demand at the first AI request.")
    return 0


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
