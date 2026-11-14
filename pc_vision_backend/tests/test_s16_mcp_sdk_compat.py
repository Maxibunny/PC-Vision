"""The real FastMCP 4.x SDK uses snake_case for protocol fields.

A minimal SDK-shaped fake catches field name regressions without installing
FastMCP in the build container; real HTTP smoke lives in pcvision_mcp.smoke.
"""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


class ToolStub:
    __slots__ = ("name", "description", "input_schema")

    def __init__(self, name, schema):
        self.name = name
        self.description = "Test method"
        self.input_schema = schema


class ResultStub:
    __slots__ = ("is_error", "data", "content")

    def __init__(self, data, *, is_error=False):
        self.is_error = is_error
        self.data = data
        self.content = []


class FastMCPClientStub:
    output = ResultStub({"ok": True, "image": {"image_id": "uuid"}})
    calls = []

    def __init__(self, url):
        self.url = url

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    async def list_tools(self):
        return [ToolStub("cv_gaussian_filter", {"type": "object", "required": ["image_id"]})]

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return self.output


class FastMCPSDKFieldTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        sdk = types.ModuleType("fastmcp")
        sdk.Client = FastMCPClientStub
        path = Path(__file__).resolve().parents[1] / "pcvision_mcp" / "client.py"
        spec = importlib.util.spec_from_file_location("pcvision_mcp_client_sdk_fields_test", path)
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"fastmcp": sdk}):
            spec.loader.exec_module(module)
        cls.adapter = module.PCVisionMCPClient

    def setUp(self):
        FastMCPClientStub.output = ResultStub({"ok": True, "image": {"image_id": "uuid"}})
        FastMCPClientStub.calls = []
        self.client = self.adapter()

    async def test_list_tools_uses_snake_case_input_schema(self):
        found = await self.client.list_tools()
        self.assertEqual(found[0]["name"], "cv_gaussian_filter")
        self.assertEqual(found[0]["input_schema"]["required"], ["image_id"])

    async def test_call_tool_uses_snake_case_error_and_structured_data(self):
        answer = await self.client.call_tool("ingest_image", {"image_base64": "AA=="})
        self.assertTrue(answer["ok"])
        self.assertEqual(FastMCPClientStub.calls[0][0], "ingest_image")

    async def test_mcp_error_is_not_misreported_as_success(self):
        FastMCPClientStub.output = ResultStub({"ok": False}, is_error=True)
        with self.assertRaisesRegex(RuntimeError, "MCP tool returned an error"):
            await self.client.call_tool("cv_gaussian_filter", {"image_id": "valid"})

    async def test_invalid_structured_response_is_rejected(self):
        FastMCPClientStub.output = ResultStub("invalid")
        with self.assertRaisesRegex(RuntimeError, "structured"):
            await self.client.call_tool("ingest_image", {})

    async def test_tool_allowlist_stays_active(self):
        with self.assertRaisesRegex(ValueError, "whitelist"):
            await self.client.call_tool("delete_files", {})
        self.assertFalse(FastMCPClientStub.calls)


if __name__ == "__main__":
    unittest.main()
