"""Real local HTTP smoke of S15; needs Django + MCP + Ollama started on Windows.

No external photos or data are downloaded. Creates an in-memory test PNG.
"""
from __future__ import annotations

import base64
import io
import json
from urllib import request, error
import uuid

from PIL import Image, ImageDraw

BASE = "http://127.0.0.1:8000/api/ai/agent/"


def post(endpoint: str, fields: dict[str, str], image_bytes: bytes) -> dict:
    boundary = "pcvision-" + uuid.uuid4().hex
    chunks = []
    for key, value in fields.items():
        chunks.append((f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n").encode("utf-8"))
    chunks.append((f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; "
                   f"filename=\"test.png\"\r\nContent-Type: image/png\r\n\r\n").encode("utf-8"))
    chunks.append(image_bytes)
    chunks.append(f"\r\n--{boundary}--\r\n".encode("ascii"))
    req = request.Request(BASE + endpoint, data=b"".join(chunks),
                          headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, method="POST")
    try:
        with request.urlopen(req, timeout=240) as response:
            data = json.loads(response.read(8 * 1024 * 1024))
    except error.HTTPError as exc:
        print("FAILED", endpoint, "HTTP", exc.code, exc.read(2000).decode("utf-8", errors="replace"))
        raise SystemExit(1) from exc
    if not isinstance(data, dict):
        raise RuntimeError("Invalid REST response")
    return data


def main():
    image = Image.new("RGB", (280, 200), (28, 52, 85))
    draw = ImageDraw.Draw(image)
    draw.ellipse((25, 25, 180, 170), fill=(210, 180, 110))
    draw.rectangle((150, 60, 270, 180), fill=(60, 160, 180))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    raw = buffer.getvalue()
    print("[S15] 1/2 Proposing a single MCP CV tool with Qwen3-VL...")
    plan = post("plan/", {"prompt": "Примени мягкое гауссово размытие к этой фотографии"}, raw)
    if plan.get("executed_tools") or not plan.get("requires_confirmation"):
        raise RuntimeError("Unsafe behavior: model plan unexpectedly executed")
    print("[S15] Proposed:", plan.get("tool_name"), plan.get("parameters"))
    print("[S15] 2/2 Confirming signed plan and calling FastMCP...")
    output = post("execute/", {"plan_token": plan["plan_token"]}, raw)
    if not output.get("image_processed") or not output.get("executed_tools"):
        raise RuntimeError("MCP execution was not confirmed")
    uri = output.get("result_image", "")
    if ";base64," not in uri:
        raise RuntimeError("MCP result image missing")
    from PIL import Image as PilImage
    with PilImage.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1], validate=True))) as decoded:
        decoded.verify()
    print("PASS: tools/list → VLM JSON plan → signed confirmation → MCP tools/call")
    print("Tool:", output["tool_name"], "result_id:", output["result_id"])
    if output.get("downscaled"):
        print("MCP working image resized:", output.get("working_size"))


if __name__ == "__main__":
    main()
