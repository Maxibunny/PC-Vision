"""S18 read-only PC Vision baseline. Run from repository root or backend directory.

Produces a small JSON report; does not inspect private image contents or modify services.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "pc_vision_backend"
ANDROID = ROOT / "pc-vision-android"

TRACKED = {
    "django_settings": BACKEND / "backend/settings.py",
    "django_urls": BACKEND / "vision/urls.py",
    "mcp_server": BACKEND / "pcvision_mcp/server.py",
    "mcp_tools": BACKEND / "pcvision_mcp/generated_tools.py",
    "android_entry": ANDROID / "app/src/main/java/com/example/pc_vision/MainActivity.kt",
    "android_root_ui": ANDROID / "app/src/main/java/com/example/pc_vision/ui/screens/PcVisionScreen.kt",
    "android_home_ui": ANDROID / "app/src/main/java/com/example/pc_vision/ui/screens/PcVisionBrowseScreens.kt",
    "gradle_wrapper": ANDROID / "gradlew.bat",
    "audit_launcher": ROOT / "13_FINAL_AUDIT.cmd",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_report() -> dict:
    artifacts = {}
    for key, path in TRACKED.items():
        exists = path.is_file()
        artifacts[key] = {
            "path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "exists": exists,
            "sha256": sha256(path) if exists else None,
        }
    audit_path = BACKEND / "PCVISION_FINAL_AUDIT.json"
    audit = None
    audit_error = None
    if audit_path.is_file():
        try:
            data = json.loads(audit_path.read_text(encoding="utf-8-sig"))
            audit = {"generated_at_utc": data.get("generated_at_utc"),
                     "summary": data.get("summary"),
                     "source": "pc_vision_backend/PCVISION_FINAL_AUDIT.json"}
        except (ValueError, OSError) as exc:
            audit_error = f"Could not parse previous audit: {type(exc).__name__}"
    return {
        "schema": 1,
        "stage": "S18",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "kind": "static_baseline_not_runtime_verification",
        "artifacts": artifacts,
        "previous_audit": audit,
        "previous_audit_error": audit_error,
        "checks": {"files_found": sum(int(item["exists"]) for item in artifacts.values()),
                   "files_expected": len(artifacts)},
        "manual_checks_required": [
            "13_FINAL_AUDIT.cmd with Django, MCP and Ollama running",
            "Android build and launch on emulator",
            "Image upload, AI plan, confirmed MCP edit, resulting image and step history",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "PCVISION_S18_BASELINE.json")
    args = parser.parse_args()
    report = build_report()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"S18 baseline: {report['checks']['files_found']}/{report['checks']['files_expected']} essential files; {args.output}")
    if report["checks"]["files_found"] != report["checks"]["files_expected"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
