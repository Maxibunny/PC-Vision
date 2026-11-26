"""Actual FastMCP in-memory protocol, not the ServiceClient test double."""
import asyncio
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image
from pcvision_mcp.storage import MCPImageStore
from vision.pipeline_mcp import execute_mcp, digest

try:
    from fastmcp import Client
except ModuleNotFoundError as exc:
    if exc.name != "fastmcp": raise
    Client = None


@unittest.skipUnless(Client is not None, "Install FastMCP for real protocol test")
class FastMCPPipelineWireTests(unittest.TestCase):
    def test_pipeline_uses_real_sdk_and_lossless_pixels(self):
        from pcvision_mcp.server import mcp
        class InMemoryClient:
            async def list_tools(self):
                async with Client(mcp) as client:
                    return [{"name": t.name, "input_schema": t.input_schema} for t in await client.list_tools()]
            async def call_tool(self, name, args):
                async with Client(mcp) as client:
                    result = await client.call_tool(name, args)
                    if result.is_error: raise RuntimeError("MCP returned error")
                    return result.data
        async def scenario():
            with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"PCVISION_MCP_STORAGE_DIR": temp}):
                image = Image.new("RGB", (16, 16)); image.putpixel((0, 0), (255, 30, 5))
                stream = io.BytesIO(); image.save(stream, "PNG"); raw = stream.getvalue()
                store = MCPImageStore(Path(temp)); adapter = InMemoryClient()
                a, _, trace = await execute_mcp(raw, "image/png", digest(raw), "flip_horizontal", {}, client=adapter, store=store)
                b, _, second = await execute_mcp(a, "image/png", digest(a), "flip_vertical", {}, client=adapter, store=store)
                self.assertEqual(Image.open(io.BytesIO(b)).getpixel((15, 15)), (255, 30, 5))
                self.assertEqual(trace["output_sha256"], second["input_sha256"])
                self.assertEqual(list(Path(temp).iterdir()), [])
        asyncio.run(scenario())
