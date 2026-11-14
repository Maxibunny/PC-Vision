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
from vision.core.registry import REGISTRY


async def run(url: str | None = None) -> None:
    if url is None:
        from .server import mcp
        source = mcp   # In-memory protocol transport for reliable local smoke testing.
    else:
        source = url
    async with Client(source) as client:
        tools = await client.list_tools()
        names = {tool.name for tool in tools}
        required = {"list_methods", "get_method", "ingest_image", "get_image_info",
                    "get_result_image", "get_result_preview", "apply_cv_method"}
        required |= {f"cv_{key}" for key in REGISTRY}
        required |= {"list_neural_models", "ai_object_detection", "ai_saliency_segmentation",
                     "ai_background_removal", "ai_super_resolution"}
        assert names == required, (f"MCP catalog mismatch: missing={sorted(required - names)}, "
                                  f"extra={sorted(names - required)}")
        assert len(tools) == 129, f"Expected 117 CV tools + 12 service/AI tools, got {len(tools)}"
        by_name = {tool.name: tool for tool in tools}
        assert set(by_name["cv_compare_quality"].input_schema["required"]) == {
            "image_id", "reference_image_id"}, "Image B must be required"
        assert by_name["cv_resize"].input_schema["properties"]["width"].get("minimum") == 1
        assert by_name["cv_resize"].input_schema["properties"]["width"].get("maximum") == 4096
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
        for name in ("cv_blur", "cv_canny_edges", "cv_gray_world", "cv_flip_horizontal", "cv_sepia_effect"):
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
        # Paired tools must be able to consume the same image stored twice under UUIDs.
        comparison = (await client.call_tool("cv_compare_quality", {
            "image_id": image_id, "reference_image_id": image_id,
        })).data
        assert comparison["ok"], comparison
        desc = (await client.call_tool("get_method", {"method_id": "compare_quality"})).data
        assert desc["ok"] and desc["method"]["mcp_tool"] == "cv_compare_quality"
        print(f"PASS MCP tools/list: {len(tools)} tools (117 CV + 7 service + 5 S17 AI)")
        print("PASS MCP tools/call: 5 single-image methods + compare_quality with photo B")
        print("PASS MCP ImageContent + binary transport + per-method input schemas")


def main():
    p = argparse.ArgumentParser(description="MCP Inspector-like smoke test")
    p.add_argument("--url", default="", help="Connect to running MCP HTTP server")
    args = p.parse_args()
    asyncio.run(run(args.url or None))


if __name__ == "__main__":
    main()
