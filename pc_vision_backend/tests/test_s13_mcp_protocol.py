"""Actual FastMCP tools/list and tools/call integration; requires fastmcp==4.1.8."""
import asyncio
import base64
import io
import os
import tempfile
import unittest

from PIL import Image

try:
    from fastmcp import Client
except ModuleNotFoundError as exc:
    if exc.name != "fastmcp":
        raise
    Client = None

if Client is not None:
    from pcvision_mcp.server import mcp
else:
    mcp = None

from vision.core.registry import REGISTRY


@unittest.skipUnless(Client is not None, "Install FastMCP for in-memory wire-protocol tests")
class S13MCPProtocolTests(unittest.TestCase):
    def test_list_all_cv_tools_and_invoke_single_and_pair(self):
        async def run():
            with tempfile.TemporaryDirectory() as temp:
                old = os.environ.get("PCVISION_MCP_STORAGE_DIR")
                os.environ["PCVISION_MCP_STORAGE_DIR"] = temp
                try:
                    async with Client(mcp) as client:
                        tools = {tool.name: tool for tool in await client.list_tools()}
                        self.assertEqual({f"cv_{key}" for key in REGISTRY},
                                         {key for key in tools if key.startswith("cv_") and key != "apply_cv_method"})
                        self.assertEqual(len(tools), 129)
                        self.assertTrue({'list_neural_models', 'ai_object_detection',
                                         'ai_saliency_segmentation', 'ai_background_removal',
                                         'ai_super_resolution'} <= set(tools))
                        availability = await client.call_tool('list_neural_models', {})
                        self.assertEqual(len(availability.data['operations']), 4)
                        self.assertEqual(set(tools["cv_compare_quality"].input_schema["required"]),
                                         {"image_id", "reference_image_id"})
                        self.assertIn("maximum", tools["cv_resize"].input_schema["properties"]["width"])
                        raw = io.BytesIO()
                        Image.new("RGB", (96, 96), (210, 30, 45)).save(raw, format="PNG")
                        uploaded = await client.call_tool("ingest_image", {
                            "image_base64": base64.b64encode(raw.getvalue()).decode(),
                            "mime_type": "image/png",
                        })
                        image_id = uploaded.data["image"]["image_id"]
                        res = await client.call_tool("cv_flip_horizontal", {"image_id": image_id})
                        self.assertTrue(res.data["ok"], res.data)
                        compare = await client.call_tool("cv_compare_quality", {
                            "image_id": image_id, "reference_image_id": image_id,
                        })
                        self.assertTrue(compare.data["ok"], compare.data)
                        invalid = await client.call_tool("cv_flip_horizontal", {"image_id": "../secret"})
                        self.assertFalse(invalid.data["ok"])
                finally:
                    if old is None:
                        os.environ.pop("PCVISION_MCP_STORAGE_DIR", None)
                    else:
                        os.environ["PCVISION_MCP_STORAGE_DIR"] = old
        asyncio.run(run())
