r"""PC Vision reproducible local acceptance audit.

Run from the backend directory:
  .venv\Scripts\python.exe -m vision.audit --full --require-services

No downloads, migrations, deletion, image uploads, or changes to production data.
Only Django's isolated test runner may create a temporary test database.
"""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import importlib.util
import json
import os
import re
from pathlib import Path
import subprocess
import sys
from urllib.request import Request, urlopen

from vision.core.registry import REGISTRY
from vision.neural.models import MODEL_SPECS, file_is_verified

BACKEND = Path(__file__).resolve().parents[1]
REPORT = BACKEND / "PCVISION_FINAL_AUDIT.json"
UNITTEST_LOG = BACKEND / "PCVISION_UNITTEST_FAILURES.log"
EXPECTED_CV = 117
EXPECTED_MCP = 129
EXPECTED_AI = 4


class Audit:
    def __init__(self, full: bool, require_services: bool):
        self.full = full
        self.require_services = require_services
        self.results: list[dict] = []

    def add(self, name: str, status: str, detail: str) -> None:
        self.results.append({"name": name, "status": status, "detail": detail[:1400]})
        print(f"[{status:4}] {name}: {detail[:180]}", flush=True)

    def service(self, name: str, available: bool, detail: str):
        self.add(name, "PASS" if available else ("FAIL" if self.require_services else "WARN"), detail)

    def command(self, name: str, args: list[str], *, timeout: int = 240, env: dict | None = None) -> bool:
        try:
            completed = subprocess.run(args, cwd=BACKEND, env=env,
                                       capture_output=True, text=True, errors="replace", timeout=timeout)
            # Some Windows-native libraries output UTF-16-looking interleaved NULs.
            # They should not turn the JSON report into an unreadable text blob.
            output = (completed.stdout + "\n" + completed.stderr).replace("\x00", "").strip()
            test_failures = re.findall(r"^(?:FAIL|ERROR):\s+([^\r\n]+)", output, re.MULTILINE)
            summary = [line.strip() for line in output.splitlines() if line.strip().startswith((
                "Ran ", "OK", "FAILED", "System check identified", "Found ",
                "Creating test database", "Destroying test database", "PASS ", "FAIL "))]
            if name == "Python unittest":
                if completed.returncode:
                    # Full per-test tracebacks are kept separately, not truncated to
                    # the 1400-character audit summary. Local file is Git-ignored.
                    UNITTEST_LOG.write_text(output[-2_000_000:] + "\n", encoding="utf-8")
                else:
                    UNITTEST_LOG.unlink(missing_ok=True)
            detail = "; ".join(summary[-6:]) if summary else output[-900:]
            if test_failures:
                detail += "; упавшие тесты: " + ", ".join(test_failures[:12])
                if len(test_failures) > 12:
                    detail += f" (+{len(test_failures) - 12})"
            if name == "Python unittest" and completed.returncode:
                detail += f"; полный traceback: {UNITTEST_LOG.name}"
            self.add(name, "PASS" if completed.returncode == 0 else "FAIL",
                     f"exit={completed.returncode}; {detail}")
            return completed.returncode == 0
        except (subprocess.TimeoutExpired, OSError) as exc:
            self.add(name, "FAIL", f"Не удалось выполнить: {type(exc).__name__}: {exc}")
            return False

    def check_catalog(self):
        count = len(REGISTRY)
        self.add("Каталог CV", "PASS" if count == EXPECTED_CV else "FAIL",
                 f"{count} методов (ожидается {EXPECTED_CV} для версии №29)")
        for key, spec in MODEL_SPECS.items():
            verified = file_is_verified(spec)
            self.add(f"ONNX SHA-256: {key}", "PASS" if verified else "WARN",
                     f"{'Вес проверен' if verified else 'Отсутствует или нарушена контрольная сумма'}: {spec.filename}")
        self.add("ONNX Runtime", "PASS" if importlib.util.find_spec("onnxruntime") else "WARN",
                 "Модуль доступен" if importlib.util.find_spec("onnxruntime") else "Нет в этом Python; запустите 11_SETUP_NEURAL_MODELS.cmd")

    def check_http(self):
        def get(url: str) -> dict:
            with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=3) as response:
                return json.load(response)
        try:
            data = get("http://127.0.0.1:8000/api/health/")
            self.service("Django HTTP", data.get("status") == "ok", str(data))
        except Exception as exc:
            self.service("Django HTTP", False, f"Нет ответа: {type(exc).__name__}: {exc}")
            return
        try:
            data = get("http://127.0.0.1:8000/api/methods/")
            methods = data.get("methods", [])
            self.service("Django REST каталог", len(methods) == EXPECTED_CV, f"{len(methods)} методов")
        except Exception as exc:
            self.service("Django REST каталог", False, str(exc))
        try:
            data = get("http://127.0.0.1:8000/api/ai/neural/status/")
            operations = data.get("operations", [])
            ready = data.get("ready_count", 0)
            self.service("ONNX REST каталог", len(operations) == EXPECTED_AI and ready == EXPECTED_AI,
                         f"{ready}/{len(operations)} операций READY")
        except Exception as exc:
            self.service("ONNX REST каталог", False, str(exc))
        try:
            data = get("http://127.0.0.1:8000/api/ai/status/")
            self.add("Ollama через Django", "PASS" if isinstance(data, dict) else "WARN",
                     "AI status API ответил; отдельно проверяется Ollama /api/tags")
        except Exception as exc:
            self.service("AI status API", False, str(exc))

    def check_ollama(self):
        try:
            with urlopen("http://127.0.0.1:11434/api/tags", timeout=4) as response:
                data = json.load(response)
            tags = {item.get("name", "") for item in data.get("models", [])}
            present = "qwen3-vl:2b-instruct" in tags
            self.service("Ollama Qwen3-VL", present,
                         "Установлена qwen3-vl:2b-instruct" if present else "Запустите 10_START_OLLAMA.cmd и загрузите qwen3-vl:2b-instruct")
        except Exception as exc:
            self.service("Ollama Qwen3-VL", False, f"Нет ответа: {type(exc).__name__}: {exc}")

    def check_mcp(self):
        if importlib.util.find_spec("fastmcp") is None:
            self.service("MCP protocol", False, "Пакет fastmcp отсутствует в Python")
            return
        async def connect():
            from pcvision_mcp.client import PCVisionMCPClient
            return await asyncio.wait_for(PCVisionMCPClient().list_tools(), timeout=25)
        try:
            tools = asyncio.run(connect())
            names = [item["name"] for item in tools]
            cv = [n for n in names if n.startswith("cv_")]
            ok = len(names) == EXPECTED_MCP and len(set(names)) == len(names) and len(cv) == EXPECTED_CV
            self.service("MCP tools/list", ok,
                         f"{len(names)} инструментов, {len(cv)} CV, {len(set(names))} уникальных")
        except Exception as exc:
            self.service("MCP tools/list", False, f"Нет соединения: {type(exc).__name__}: {exc}")

    def run(self):
        self.check_catalog()
        if os.getenv("PCVISION_DEBUG", "1") == "1":
            self.add("Безопасность dev-сервера", "WARN",
                     "PCVISION_DEBUG=1; только локальная разработка, не публикуйте порты 8000/8765")
        if importlib.util.find_spec("django") is not None:
            self.command("Django system check", [sys.executable, "manage.py", "check"], timeout=40)
        else:
            self.service("Django system check", False, "Django не установлен в этом окружении")
        self.command("Python unittest", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-q"])
        self.check_http()
        self.check_mcp()
        self.check_ollama()
        if self.full:
            if importlib.util.find_spec("django") is not None:
                env = os.environ.copy()
                env["PCVISION_RUN_DB_TESTS"] = "1"
                self.command("Django DB integration tests",
                             [sys.executable, "manage.py", "test", "tests.test_s11_server_batch_db", "-v", "1"],
                             timeout=180, env=env)
            else:
                self.service("Django DB integration tests", False, "Django отсутствует")
            if importlib.util.find_spec("onnxruntime") is not None and all(file_is_verified(m) for m in MODEL_SPECS.values()):
                self.command("Real ONNX inference", [sys.executable, "-m", "vision.neural.smoke"], timeout=180)
            else:
                self.add("Real ONNX inference", "WARN", "Не установлены runtime или веса")
        report = {
            "schema": 1,
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "mode": "full" if self.full else "quick",
            "note": "PASS локального теста не заменяет проверку на Android-эмуляторе и экспертную оценку качества",
            "summary": {key: sum(item["status"] == key for item in self.results) for key in ("PASS", "WARN", "FAIL")},
            "checks": self.results,
        }
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nОтчёт: {REPORT}\nИтого: {report['summary']}", flush=True)
        return 1 if report["summary"]["FAIL"] else 0


def main():
    parser = argparse.ArgumentParser(description="PC Vision final audit: never modifies personal images or databases")
    parser.add_argument("--full", action="store_true", help="Include isolated Django DB tests and actual ONNX inference")
    parser.add_argument("--require-services", action="store_true", help="Treat absent Django/MCP/Ollama services as failures")
    args = parser.parse_args()
    raise SystemExit(Audit(args.full, args.require_services).run())


if __name__ == "__main__":
    main()
