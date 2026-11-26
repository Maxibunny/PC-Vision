"""Real local HTTP smoke: synthetic image -> worker -> two persisted CV outputs.
Only the newly created test project is deleted, including on failure if possible.
No personal image is read or transferred. No Django imports needed.
"""
import io
import json
import os
import hashlib
import sys
import time
import uuid
from urllib.request import Request, build_opener, ProxyHandler
from PIL import Image

BASE = "http://127.0.0.1:8000/api/"
HTTP = build_opener(ProxyHandler({}))


def request(path, method="GET", payload=None, content_type=None):
    headers = {"X-PCVision-Local": "1"}
    token = os.getenv("PCVISION_PROJECT_TOKEN", "")
    if token:
        headers["X-PCVision-Token"] = token
    if content_type:
        headers["Content-Type"] = content_type
    with HTTP.open(Request(BASE + path, data=payload, headers=headers, method=method), timeout=10) as response:
        return response.read()


def api(path, method="GET", data=None):
    return json.loads(request(path, method, json.dumps(data).encode() if data is not None else None,
                              "application/json" if data is not None else None))


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(backend="local"):
    project = run_id = None
    success = False
    try:
        check(api("pipeline/health/").get("pipeline_protocol") == 2, "S23 Django not running")
        if backend == "mcp":
            check(api("pipeline/health/").get("mcp_pipeline") is True, "S25 Django not running")
        image = Image.new("RGB", (12, 12), (0, 0, 0))
        image.putpixel((0, 0), (255, 20, 30))
        out = io.BytesIO()
        image.save(out, "PNG")
        original = out.getvalue()
        boundary = uuid.uuid4().hex
        multipart = (f'--{boundary}\r\nContent-Disposition: form-data; name="title"\r\n\r\nS23 smoke {boundary}\r\n'
                     f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="synthetic.png"\r\n'
                     'Content-Type: image/png\r\n\r\n').encode() + original + f'\r\n--{boundary}--\r\n'.encode()
        created = json.loads(request("projects/", "POST", multipart, f"multipart/form-data; boundary={boundary}"))
        project = created["id"]
        base = created["current_version_id"]
        root = f"projects/{project}/"
        queued = api(root + "runs/", "POST", {"base_version_id": base,
                     "execution_backend": backend,
                     "steps": [{"method_id": "flip_horizontal"}, {"method_id": "flip_vertical"}]})
        run_id = queued["id"]
        end = time.monotonic() + 60
        while True:
            state = api(root + f"runs/{run_id}/")
            if state["status"] not in ("planned", "running"):
                break
            check(time.monotonic() < end, "Timeout: check worker console")
            time.sleep(0.5)
        check(state["status"] == "done" and state["completed_steps"] == 2, f"Pipeline failed: {state['status']}")
        check(state["activated"], "Final version not activated")
        steps = state["steps"]
        check(steps[0]["input_version_id"] == base and steps[1]["input_version_id"] == steps[0]["output_version"]["id"], "Broken history")
        check(request(root + f"versions/{base}/image/") == original, "Original bytes changed")
        for step, pixel in zip(steps, [(11, 0), (11, 11)]):
            vid = step["output_version"]["id"]
            output = request(root + f"versions/{vid}/image/")
            if backend == "mcp":
                trace = step["execution_trace"]
                check(trace["backend"] == "mcp" and trace["tool"] == "cv_" + step["method_id"], "No real MCP trace")
                check(trace["output_sha256"] == hashlib.sha256(output).hexdigest(), "Output checksum mismatch")
                check(trace["input_sha256"] == hashlib.sha256(request(root + f"versions/{step['input_version_id']}/image/")).hexdigest(), "Input checksum mismatch")
            with Image.open(io.BytesIO(output)) as result:
                check(result.getpixel(pixel) == (255, 20, 30), f"Wrong output pixel at {pixel}")
        check(len(api(root)["versions"]) == 3, "Expected 3 versions (original + two outputs)")
        print(f"[PASS] Real Django + worker + {backend} + two CV steps + 3 versions + original preserved")
        success = True
    except Exception as exc:
        print(f"[FAIL] {type(exc).__name__}: {exc}")
    finally:
        if project:
            try:
                if run_id:
                    api(f"projects/{project}/runs/{run_id}/cancel/", "POST")
                api(f"projects/{project}/", "DELETE")
                print("[PASS] Synthetic project removed")
            except Exception as exc:
                print(f"[WARN] Could not delete synthetic project {project}: {exc}")
                success = False
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(run("mcp" if "--mcp" in sys.argv else "local"))
