"""S15 model-to-MCP workflow, exercised without a network or FastMCP dependency."""
import asyncio
import base64
import json
import unittest
from unittest.mock import Mock

from PIL import Image

from pcvision_mcp.function_calling import to_model_tools
from vision.ai.agent import (
    AgentError, model_prompt, perform, prepare_upload, propose, select_candidates,
    validate_proposal,
)
from vision.core.registry import REGISTRY


class FakeClient:
    def __init__(self, names=None):
        self.calls = []
        self.tools = [dict(name=name, description=name,
                           input_schema={"type": "object", "properties": {"image_id": {"type": "string"}}})
                      for name in (names or ["cv_" + k for k in REGISTRY])]

    async def list_tools(self):
        self.calls.append(("tools/list", {}))
        return self.tools

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        if name == "ingest_image":
            import hashlib
            raw = base64.b64decode(arguments["image_base64"])
            assert arguments["sha256"] == hashlib.sha256(raw).hexdigest()
            return {"ok": True, "image": {"image_id": "3a7a707e-0ccb-4eb4-b6e7-7ffbd50e37b0"}}
        if name == "get_result_image":
            return {"ok": True, "image": {"mime_type": "image/png", "image_base64": "iVBORw0KGgo="}}
        return {"ok": True, "result_id": "8a2131aa-85ba-48e4-85ad-3d9ce8c79745"}


class FakeModel:
    def __init__(self, tool, params=None):
        self.tool = tool
        self.params = params if params is not None else {}
        self.calls = []

    def chat(self, prompt, image, **kwargs):
        self.calls.append((prompt, image, kwargs))
        return {"reply": json.dumps({"tool_name": self.tool, "parameters": self.params,
                                     "reason": "Выбран по запросу", "confidence": .8})}


class S15AgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.img = Image.new("RGB", (128, 96), (120, 130, 140))
        cls.names = {"cv_" + key for key in REGISTRY}

    def test_finds_noise_and_sharpness(self):
        self.assertEqual(select_candidates("Убери шум", self.names)[0], "nlm_denoise")
        self.assertEqual(select_candidates("Сделай резче", self.names)[0], "unsharp_mask")

    def test_pair_excluded_without_b(self):
        self.assertNotIn("compare_quality", select_candidates("сравни", self.names, False))
        self.assertIn("compare_quality", select_candidates("сравни", self.names, True))

    def test_all_candidates_actual_tools(self):
        for prompt in ("резкость", "порог", "удали шум", "настрой цвет"):
            tools = select_candidates(prompt, self.names)
            self.assertLessEqual(len(tools), 8)
            self.assertTrue(all(f"cv_{name}" in self.names for name in tools))
            self.assertLess(len(model_prompt(prompt, tools)), 2501)

    def test_validated_plan_has_defaults(self):
        plan = validate_proposal('{"tool_name":"cv_gaussian_filter","parameters":{"kernel_size":5}}',
                                 ["gaussian_filter"])
        self.assertEqual(plan["parameters"]["kernel_size"], 5)
        self.assertIn("sigma", plan["parameters"])

    def test_disallow_non_catalog_tool(self):
        with self.assertRaises(AgentError):
            validate_proposal('{"tool_name":"delete_files","parameters":{}}', ["gaussian_filter"])

    def test_disallow_hallucinated_params(self):
        with self.assertRaises(AgentError):
            validate_proposal('{"tool_name":"cv_gaussian_filter","parameters":{"python_code":"rm -rf"}}', ["gaussian_filter"])

    def test_disallow_file_paths(self):
        with self.assertRaises(AgentError):
            validate_proposal('{"tool_name":"cv_gaussian_filter","parameters":{"path":"C:/"}}', ["gaussian_filter"])

    def test_disallow_even_kernel_and_bad_canny(self):
        for tool, args, chosen in [
            ("cv_gaussian_filter", {"kernel_size":4}, "gaussian_filter"),
            ("cv_canny_edges", {"low_threshold":150, "high_threshold":70}, "canny_edges"),
            ("cv_canny_edges", {"aperture_size":3}, "canny_edges"),
        ]:
            with self.subTest(tool=tool):
                with self.assertRaises(AgentError):
                    validate_proposal(json.dumps({"tool_name":tool,"parameters":args}), [chosen])

    def test_invalid_json_and_nan_confidence(self):
        with self.assertRaises(AgentError):
            validate_proposal("not json", ["gaussian_filter"])
        with self.assertRaises(AgentError):
            validate_proposal('{"tool_name":"cv_gaussian_filter","confidence":NaN}', ["gaussian_filter"])

    def test_large_image_is_explicitly_resized(self):
        data = prepare_upload(Image.new("RGB", (2600, 1800), "blue"))
        self.assertTrue(data["downscaled"])
        self.assertLessEqual(data["working_size"][0] * data["working_size"][1], 1_800_000)
        self.assertEqual(data["original_size"], [2600, 1800])

    def test_alpha_is_preserved_in_mcp_upload(self):
        data = prepare_upload(Image.new("RGBA", (100, 80), (1, 2, 3, 15)))
        self.assertEqual(data["mime_type"], "image/png")
        self.assertFalse(data["downscaled"])

    def test_propose_calls_tools_list_and_model_not_tool_execution(self):
        client = FakeClient()
        model = FakeModel("cv_gaussian_filter", {"kernel_size":5})
        plan = asyncio.run(propose("Слегка размыть", self.img, has_reference=False, model=model, client=client))
        self.assertEqual(plan["tool_name"], "cv_gaussian_filter")
        self.assertEqual([item[0] for item in client.calls], ["tools/list"])
        self.assertTrue(model.calls[0][2]["json_mode"])

    def test_propose_rejects_unlisted_tool(self):
        with self.assertRaises(AgentError):
            asyncio.run(propose("Размыть", self.img, has_reference=False,
                                model=FakeModel("cv_gaussian_filter"),
                                client=FakeClient(["cv_rotate_90"])))

    def test_propose_without_tools(self):
        with self.assertRaises(AgentError):
            asyncio.run(propose("Размыть", self.img, has_reference=False,
                                model=FakeModel("cv_gaussian_filter"), client=FakeClient(["non_tool"])))

    def test_execute_uses_named_mcp_tool_and_result_transport(self):
        client = FakeClient()
        plan = validate_proposal('{"tool_name":"cv_gaussian_filter","parameters":{}}', ["gaussian_filter"])
        output = asyncio.run(perform(plan, self.img, client=client))
        self.assertTrue(output["result_image"].startswith("data:image/png;base64,"))
        self.assertEqual([item[0] for item in client.calls],
                         ["ingest_image", "cv_gaussian_filter", "get_result_image"])
        self.assertEqual(client.calls[1][1]["kernel_size"], 7)

    def test_execute_canny_compatibility(self):
        client = FakeClient()
        plan = validate_proposal('{"tool_name":"cv_canny_edges","parameters":{}}', ["canny_edges"])
        asyncio.run(perform(plan, self.img, client=client))
        self.assertEqual(set(client.calls[1][1]), {"image_id", "low_threshold", "high_threshold", "blur_size"})

    def test_execute_requires_secondary_image(self):
        plan = validate_proposal('{"tool_name":"cv_compare_quality","parameters":{}}', ["compare_quality"])
        with self.assertRaises(AgentError):
            asyncio.run(perform(plan, self.img, client=FakeClient()))

    def test_execute_paired_uploads_both(self):
        client = FakeClient()
        plan = validate_proposal('{"tool_name":"cv_compare_quality","parameters":{}}', ["compare_quality"])
        asyncio.run(perform(plan, self.img, reference=self.img, client=client))
        self.assertEqual([x[0] for x in client.calls],
                         ["ingest_image", "ingest_image", "cv_compare_quality", "get_result_image"])
        self.assertIn("reference_image_id", client.calls[2][1])

    def test_mcp_error_aborts_without_fallback(self):
        class Fail(FakeClient):
            async def call_tool(self, name, arguments):
                return {"ok": False, "error": {"code": "NO", "message": "Failed"}}
        plan = validate_proposal('{"tool_name":"cv_gaussian_filter","parameters":{}}', ["gaussian_filter"])
        with self.assertRaises(AgentError):
            asyncio.run(perform(plan, self.img, client=Fail()))

    def test_adversarial_photo_cannot_change_allowlist(self):
        client = FakeClient()
        model = FakeModel("cv_execute_shell")
        with self.assertRaises(AgentError):
            asyncio.run(propose("Улучши фото", self.img, has_reference=False, model=model, client=client))
        self.assertEqual(len(client.calls), 1)

if __name__ == "__main__":
    unittest.main()

class S15RealCvCoreTests(unittest.TestCase):
    """MCP actions use actual existing core; no FastMCP network is claimed here."""
    def test_agent_proposal_routes_through_service_with_real_pixel_result(self):
        import io
        import tempfile
        from pathlib import Path
        from PIL import ImageChops
        from pcvision_mcp.storage import MCPImageStore
        from pcvision_mcp.service import MCPService

        class ServiceWire:
            def __init__(self, service):
                self.service = service
                self.calls = []

            async def call_tool(self, name, arguments):
                self.calls.append(name)
                if name == "ingest_image":
                    return self.service.ingest_image(**arguments)
                if name == "cv_gaussian_filter":
                    return self.service.apply_method(arguments["image_id"], "gaussian_filter", {
                        key: val for key, val in arguments.items() if key != "image_id"})
                if name == "get_result_image":
                    return self.service.get_result_image(arguments["image_id"])
                raise AssertionError(name)

        original = Image.new("RGB", (40, 40), "black")
        for y in range(40):
            for x in range(20, 40):
                original.putpixel((x, y), (255, 255, 255))
        with tempfile.TemporaryDirectory() as temp:
            wire = ServiceWire(MCPService(MCPImageStore(Path(temp))))
            plan = validate_proposal('{"tool_name":"cv_gaussian_filter","parameters":{"kernel_size":7,"sigma":2.0}}',
                                     ["gaussian_filter"])
            result = asyncio.run(perform(plan, original, client=wire))
            data = base64.b64decode(result["result_image"].split(",", 1)[1])
            with Image.open(io.BytesIO(data)) as file:
                actual = file.convert("RGB")
            self.assertEqual(actual.size, original.size)
            self.assertIsNotNone(ImageChops.difference(actual, original).getbbox())
            self.assertEqual(wire.calls, ["ingest_image", "cv_gaussian_filter", "get_result_image"])
