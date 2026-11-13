import asyncio
import json
import unittest
from pcvision_mcp.function_calling import decode_tool_call, dispatch_model_tool_call, to_model_tools


class FunctionCallingPOCTests(unittest.TestCase):
    def test_schema_conversion_and_whitelist(self):
        items = [{"name": "cv_blur", "description": "Blur photo", "input_schema": {
            "type": "object", "properties": {"radius": {"type": "number"}}}},
            {"name": "unsafe_delete_files", "description": "bad", "input_schema": {"type": "object"}},
            {"name": "cv_canny_edges", "input_schema": {"type": "object", "properties": {}}},
            {"name": "cv_blur", "input_schema": {"type": "object"}}]
        model_tools = to_model_tools(items)
        self.assertEqual([item["function"]["name"] for item in model_tools], ["cv_blur", "cv_canny_edges"])
        self.assertEqual(model_tools[0]["function"]["parameters"]["properties"]["radius"]["type"], "number")

    def test_valid_tool_call(self):
        self.assertEqual(decode_tool_call("cv_blur", '{"image_id":"uuid","radius":2}'),
                         ("cv_blur", {"image_id": "uuid", "radius": 2}))

    def test_reject_hallucination(self):
        with self.assertRaises(ValueError):
            decode_tool_call("run_shell", "{}")

    def test_reject_invalid_json_and_non_object(self):
        for raw in ('{oops}', '["oops"]', '"text"', '[]'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                decode_tool_call("cv_blur", raw)
        with self.assertRaises(ValueError):
            decode_tool_call("cv_blur", "x" * 8193)

    def test_dispatch_to_mcp_client(self):
        class FakeClient:
            async def call_tool(self, name, args):
                self.called = (name, args)
                return {"ok": True, "result_id": "demo"}
        fake = FakeClient()
        result = asyncio.run(dispatch_model_tool_call(fake, "cv_blur", {"radius": 1}))
        self.assertTrue(result["ok"])
        self.assertEqual(fake.called, ("cv_blur", {"radius": 1}))
