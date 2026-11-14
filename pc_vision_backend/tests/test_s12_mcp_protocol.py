"""Actual FastMCP protocol integration tests (run when dependency installed)."""
import asyncio
import base64
import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from test_s12_mcp_service import sample_png

try:
    from fastmcp import Client
    from pcvision_mcp.server import mcp
except ImportError:
    Client = None
    mcp = None


@unittest.skipUnless(Client is not None, "Install fastmcp==4.1.8 for MCP wire protocol tests")
class MCPProtocolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.old = os.environ.get("PCVISION_MCP_STORAGE_DIR")
        os.environ["PCVISION_MCP_STORAGE_DIR"] = self.temp.name
        self.addCleanup(self.restore)

    def restore(self):
        if self.old is None:
            os.environ.pop("PCVISION_MCP_STORAGE_DIR", None)
        else:
            os.environ["PCVISION_MCP_STORAGE_DIR"] = self.old

    def test_discovery_upload_and_processing(self):
        async def work():
            async with Client(mcp) as client:
                tools = await client.list_tools()
                names = {tool.name for tool in tools}
                self.assertTrue({"cv_blur", "cv_canny_edges", "cv_gray_world", "ingest_image"} <= names)
                for item in tools:
                    self.assertTrue(item.input_schema)
                    self.assertTrue(item.description)
                raw = sample_png()
                reply = await client.call_tool("ingest_image", {
                    "image_base64": base64.b64encode(raw).decode(), "mime_type": "image/png",
                    "sha256": hashlib.sha256(raw).hexdigest(),
                })
                self.assertTrue(reply.data["ok"], reply.data)
                original = reply.data["image"]["image_id"]
                for tool in ("cv_blur", "cv_canny_edges", "cv_gray_world", "cv_gaussian_filter"):
                    processed = await client.call_tool(tool, {"image_id": original})
                    self.assertTrue(processed.data["ok"], processed.data)
                    info = await client.call_tool("get_image_info", {"image_id": processed.data["result_id"]})
                    self.assertTrue(info.data["ok"])
                    preview = await client.call_tool("get_result_preview", {"image_id": processed.data["result_id"]})
                    self.assertTrue(any(part.type == "image" for part in preview.content))
                bad = await client.call_tool("cv_blur", {"image_id": original, "radius": -1})
                self.assertEqual(bad.data["error"]["code"], "INVALID_PARAM")
        asyncio.run(work())
