"""S13 registry parity, Pydantic wire schemas and CV execution; no FastMCP needed."""
import base64
import inspect
import io
import os
import tempfile
import unittest
from pathlib import Path
from typing import get_type_hints

from PIL import Image
from pydantic import Field, ValidationError, create_model

from pcvision_mcp.generate_tools import GENERATED_PATH, LEGACY_TOOLS, generate
from pcvision_mcp.generated_tools import GENERATED_METHOD_IDS, register_generated_tools
from pcvision_mcp.function_calling import MODEL_TOOLS, decode_tool_call, to_model_tools, tools_for_categories
from pcvision_mcp.service import MCPService
from vision.core.registry import REGISTRY, catalog


class FakeFastMCP:
    def __init__(self):
        self.tools = {}

    def tool(self, *, name, description):
        def register(fn):
            if name in self.tools:
                raise AssertionError(f"Duplicate MCP tool {name}")
            assert callable(fn)
            assert description
            self.tools[name] = (fn, description)
            return fn
        return register


def schema_for(fn):
    sig = inspect.signature(fn)
    hints = get_type_hints(fn, include_extras=True)
    fields = {}
    for name, arg in sig.parameters.items():
        default = ... if arg.default is inspect.Parameter.empty else arg.default
        fields[name] = (hints[name], default)
    model = create_model("MCPArguments", **fields)
    return model, model.model_json_schema()


class S13MCPGeneratedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake = FakeFastMCP()
        register_generated_tools(cls.fake)

    def test_generated_source_is_identical_to_registry(self):
        self.assertEqual(GENERATED_PATH.read_text(encoding="utf-8"), generate())
        self.assertEqual(len(REGISTRY), 117)
        self.assertEqual(set(GENERATED_METHOD_IDS), set(REGISTRY) - LEGACY_TOOLS)

    def test_each_registered_method_has_tool_and_android_category(self):
        names = {f"cv_{key}" for key in REGISTRY}
        self.assertEqual(len(names), 117)
        self.assertEqual(names - {f"cv_{key}" for key in LEGACY_TOOLS}, set(self.fake.tools))
        listing = MCPService().list_methods()
        self.assertEqual({x["mcp_tool"] for x in listing["methods"]}, names)
        self.assertEqual({x["method_id"] for x in listing["methods"]}, set(REGISTRY))
        for method_id, method in REGISTRY.items():
            desc = method.as_dict()
            self.assertTrue(desc["mcp_available"])
            self.assertEqual(desc["mcp_tool"], f"cv_{method_id}")
            if method_id not in LEGACY_TOOLS:
                self.assertIn(method.category, self.fake.tools[f"cv_{method_id}"][1])
                self.assertIn(method.name_ru, self.fake.tools[f"cv_{method_id}"][1])

    def test_every_signature_and_pydantic_schema_matches_registry(self):
        for method_id in GENERATED_METHOD_IDS:
            with self.subTest(method_id=method_id):
                method = REGISTRY[method_id]
                fn, desc = self.fake.tools[f"cv_{method_id}"]
                model, schema = schema_for(fn)
                expected = ["image_id"]
                if "REFERENCE_IMAGE" in method.input_types:
                    expected.append("reference_image_id")
                expected += [param.key for param in method.parameters]
                self.assertEqual(list(inspect.signature(fn).parameters), expected)
                self.assertEqual(set(schema.get("required", [])), set(expected[:2] if "REFERENCE_IMAGE" in method.input_types else ["image_id"]))
                self.assertEqual(set(schema["properties"]), set(expected))
                self.assertEqual(model(image_id="a", **({"reference_image_id": "b"} if "REFERENCE_IMAGE" in method.input_types else {})).model_dump(exclude={"image_id", "reference_image_id"}),
                                 {param.key: param.default for param in method.parameters})
                for param in method.parameters:
                    prop = schema["properties"][param.key]
                    if param.type == "enum":
                        self.assertEqual(set(prop["enum"]), set(param.choices))
                    if param.minimum is not None:
                        self.assertEqual(float(prop["minimum"]), float(param.minimum))
                    if param.maximum is not None:
                        self.assertEqual(float(prop["maximum"]), float(param.maximum))

    def test_pair_methods_require_image_b_in_mcp_schema(self):
        pair = {key for key, method in REGISTRY.items() if "REFERENCE_IMAGE" in method.input_types}
        self.assertEqual(len(pair), 6)
        for name in pair:
            fn = self.fake.tools[f"cv_{name}"][0]
            model, schema = schema_for(fn)
            self.assertIn("reference_image_id", schema["required"])
            with self.assertRaises(ValidationError):
                model(image_id="a")

    def test_range_and_enum_restrictions(self):
        model, schema = schema_for(self.fake.tools["cv_resize"][0])
        self.assertEqual(model(image_id="a").height, 480)
        with self.assertRaises(ValidationError):
            model(image_id="a", width=0)
        model, schema = schema_for(self.fake.tools["cv_align_homography"][0])
        with self.assertRaises(ValidationError):
            model(image_id="a", reference_image_id="b", mode="no_such_mode")

    def test_function_calling_accepts_registered_names_only(self):
        self.assertEqual(MODEL_TOOLS, {f"cv_{key}" for key in REGISTRY})
        self.assertEqual(decode_tool_call("cv_align_homography", {"image_id": "a", "reference_image_id": "b"})[0],
                         "cv_align_homography")
        with self.assertRaises(ValueError):
            decode_tool_call("cv_nonexistent", {})
        self.assertTrue({"cv_resize", "cv_crop"} <= tools_for_categories({"Геометрия"}))
        self.assertFalse(tools_for_categories({"НЕСУЩЕСТВУЮЩАЯ_КАТЕГОРИЯ"}))
        items = [{"name": "cv_resize", "input_schema": schema_for(self.fake.tools["cv_resize"][0])[1]},
                 {"name": "cv_align_homography", "input_schema": schema_for(self.fake.tools["cv_align_homography"][0])[1]},
                 {"name": "execute_shell", "input_schema": {"type": "object"}}]
        narrowed = to_model_tools(items, allowed={"cv_resize"})
        self.assertEqual([t["function"]["name"] for t in narrowed], ["cv_resize"])

    def test_invocation_uses_real_executor_and_image_store(self):
        with tempfile.TemporaryDirectory() as temp:
            previous = os.environ.get("PCVISION_MCP_STORAGE_DIR")
            os.environ["PCVISION_MCP_STORAGE_DIR"] = temp
            try:
                src = Image.new("RGB", (96, 96), (10, 80, 160))
                for x in range(30, 65):
                    for y in range(30, 65):
                        src.putpixel((x, y), (255, 70, 40))
                buffer = io.BytesIO()
                src.save(buffer, "PNG")
                uploaded = MCPService().ingest_image(base64.b64encode(buffer.getvalue()).decode(), "image/png")
                self.assertTrue(uploaded["ok"])
                img_id = uploaded["image"]["image_id"]
                flipped = self.fake.tools["cv_flip_horizontal"][0](image_id=img_id)
                self.assertTrue(flipped["ok"], flipped)
                self.assertTrue(all(abs(a - b) <= 4 for a, b in zip(MCPService().store.load(flipped["result_id"]).getpixel((95, 0)), src.getpixel((0, 0)))), "JPEG results may differ by a few values")
                unchanged = MCPService().store.load(img_id)
                self.assertEqual(unchanged.tobytes(), src.tobytes())
                measured = self.fake.tools["cv_compare_quality"][0](image_id=img_id, reference_image_id=img_id)
                self.assertTrue(measured["ok"], measured)
                self.assertNotEqual(measured["result_id"], img_id)
                missing = self.fake.tools["cv_compare_quality"][0](image_id=img_id, reference_image_id="broken")
                self.assertFalse(missing["ok"])
                self.assertEqual(missing["error"]["code"], "INVALID_ID")
            finally:
                if previous is None:
                    os.environ.pop("PCVISION_MCP_STORAGE_DIR", None)
                else:
                    os.environ["PCVISION_MCP_STORAGE_DIR"] = previous


if __name__ == "__main__":
    unittest.main()
