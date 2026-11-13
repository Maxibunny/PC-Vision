"""Command: python -m pcvision_mcp.smoke [--url http://127.0.0.1:8765/mcp]

Runs an actual MCP protocol client, including upload, tools/call and image readback.
No real user images are used.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import io
import json

from PIL import Image
from fastmcp import Client


async def run(url: str | None = None) -> None:
    if url is None:
        from .server import mcp
        source = mcp   # In-memory protocol transport for reliable local smoke testing.
    else:
        source = url
    async with Client(source) as client:
        tools = await client.list_tools()
        names = {tool.name for tool in tools}
        required = {"list_methods", "ingest_image", "cv_blur", "cv_canny_edges", "cv_gray_world", "get_image_info", "get_result_image"}
        assert required <= names, f"Missing MCP tools: {required - names}"
        response = await client.call_tool("list_methods", {"category": "Границы и контуры"})
        assert response.data["ok"] and response.data["count"] > 0

        image = Image.new("RGB", (96, 96), (100, 80, 65))
        for x in range(25, 75):
            for y in range(25, 75):
                image.putpixel((x, y), (230, 210, 185))
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        raw = buf.getvalue()
        ingested = (await client.call_tool("ingest_image", {
            "image_base64": base64.b64encode(raw).decode("ascii"),
            "mime_type": "image/png", "sha256": hashlib.sha256(raw).hexdigest(),
        })).data
        assert ingested["ok"], ingested
        image_id = ingested["image"]["image_id"]
        for name in ("cv_blur", "cv_canny_edges", "cv_gray_world"):
            result = (await client.call_tool(name, {"image_id": image_id})).data
            assert result["ok"], {"tool": name, "result": result}
            result_id = result["result_id"]
            downloaded = (await client.call_tool("get_result_image", {"image_id": result_id})).data
            assert downloaded["ok"]
            preview = await client.call_tool("get_result_preview", {"image_id": result_id})
            assert any(block.type == "image" for block in preview.content), "MCP ImageContent is missing"
            with Image.open(io.BytesIO(base64.b64decode(downloaded["image"]["image_base64"]))) as opened:
                assert opened.size == image.size
            print(f"PASS {name}: image_id={image_id}, result_id={result_id}")
        print(f"PASS MCP tools/list: {len(tools)} tools, image bytes transported, results valid")


def main():
    p = argparse.ArgumentParser(description="MCP Inspector-like smoke test")
    p.add_argument("--url", default="", help="Connect to running MCP HTTP server")
    args = p.parse_args()
    asyncio.run(run(args.url or None))


if __name__ == "__main__":
    main()
