"""S12 core tests: independent of FastMCP package and Django installation."""
import base64
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import uuid

from PIL import Image

from pcvision_mcp.service import MCPService
from pcvision_mcp.storage import MCPImageStore, MCPImageError, MAX_TRANSFER_BYTES
from vision.core.executor import execute
from vision.core.registry import REGISTRY


def sample_png(mode="RGB", size=(96, 96)):
    image = Image.new(mode, size, (40, 100, 160, 135) if mode == "RGBA" else (40, 100, 160))
    for x in range(30, 62):
        for y in range(30, 62):
            image.putpixel((x, y), (220, 180, 80, 220) if mode == "RGBA" else (220, 180, 80))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class MCPServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = MCPImageStore(Path(self.temp.name))
        self.service = MCPService(self.store)
        self.raw = sample_png()

    def ingest(self, data=None, mime="image/png", sha=""):
        data = self.raw if data is None else data
        return self.service.ingest_image(base64.b64encode(data).decode("ascii"), mime, sha)

    def test_catalog_consistent_with_registry(self):
        result = self.service.list_methods()
        self.assertTrue(result["ok"])
        self.assertEqual(result["count"], 117)
        self.assertEqual({m["method_id"] for m in result["methods"]}, set(REGISTRY))

    def test_catalog_category(self):
        result = self.service.list_methods("Границы и контуры")
        self.assertGreater(result["count"], 0)
        self.assertTrue(all(m["category"] == "Границы и контуры" for m in result["methods"]))
        self.assertEqual(self.service.list_methods("nonexistent")["count"], 0)

    def test_method_schema(self):
        result = self.service.get_method("canny_edges")
        self.assertTrue(result["ok"])
        self.assertIn("json_schema", result["method"])
        self.assertFalse(self.service.get_method("missing")["ok"])

    def test_ingest_bytes_and_sha(self):
        sha = hashlib.sha256(self.raw).hexdigest()
        result = self.ingest(sha=sha)
        self.assertTrue(result["ok"], result)
        identifier = result["image"]["image_id"]
        self.assertEqual(str(uuid.UUID(identifier)), identifier)
        self.assertEqual(self.store.load(identifier).size, (96, 96))
        self.assertEqual(self.service.get_image_info(identifier)["image"]["sha256"], sha)

    def test_invalid_sha_and_mime(self):
        self.assertEqual(self.ingest(sha="0" * 64)["error"]["code"], "SHA256_MISMATCH")
        self.assertEqual(self.ingest(mime="text/plain")["error"]["code"], "INVALID_MIME")
        self.assertEqual(self.ingest(sha="ABC")["error"]["code"], "INVALID_SHA256")
        self.assertEqual(self.ingest(mime="image/jpeg")["error"]["code"], "INVALID_IMAGE")

    def test_invalid_base64(self):
        self.assertEqual(self.service.ingest_image("not@base64", "image/png")["error"]["code"], "INVALID_BASE64")
        self.assertEqual(self.service.ingest_image("", "image/png")["error"]["code"], "IMAGE_TOO_LARGE")
        self.assertEqual(self.service.ingest_image("a" * (MAX_TRANSFER_BYTES * 2), "image/png")["error"]["code"], "IMAGE_TOO_LARGE")

    def test_invalid_payload(self):
        result = self.ingest(b"definitely not a PNG")
        self.assertEqual(result["error"]["code"], "INVALID_IMAGE")
        self.assertEqual(list(Path(self.temp.name).glob("*.image")), [])

    def test_pixel_limit(self):
        raw = sample_png(size=(1450, 1450))
        self.assertEqual(self.ingest(raw)["error"]["code"], "IMAGE_TOO_LARGE")

    def test_input_not_mutated(self):
        original = self.ingest()["image"]["image_id"]
        before = self.store.load(original).tobytes()
        out = self.service.apply_method(original, "blur", {"radius": 2.5})
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.store.load(original).tobytes(), before)
        self.assertNotEqual(out["result_id"], original)

    def test_result_retrieval(self):
        original = self.ingest()["image"]["image_id"]
        out = self.service.apply_method(original, "blur", {"radius": 2})
        self.assertTrue(out["ok"], out)
        result_id = out["result_id"]
        self.assertEqual(self.store.get_metadata(result_id)["kind"], "result")
        self.assertEqual(self.store.get_metadata(result_id)["source_id"], original)
        data = self.service.get_result_image(result_id)
        self.assertTrue(data["ok"])
        self.assertEqual(hashlib.sha256(base64.b64decode(data["image"]["image_base64"])).hexdigest(), data["image"]["sha256"])
        self.assertEqual(self.store.load(result_id).size, (96, 96))

    def test_result_matches_rest_executor_for_png(self):
        original = self.ingest()["image"]["image_id"]
        params = {"low_threshold": 40, "high_threshold": 90, "blur_size": 3}
        out = self.service.apply_method(original, "canny_edges", params)
        self.assertTrue(out["ok"], out)
        observed = self.store.load(out["result_id"])
        expected = execute(self.store.load(original), "canny_edges", params)
        self.assertEqual(observed.convert("RGB").tobytes(), expected.convert("RGB").tobytes())

    def test_gray_world_can_process_rgba(self):
        original = self.ingest(sample_png(mode="RGBA"))["image"]["image_id"]
        result = self.service.apply_method(original, "gray_world", {"gray_world_strength": 0.5})
        self.assertTrue(result["ok"], result)
        self.assertEqual(self.store.load(result["result_id"]).getpixel((0, 0))[3], 135)

    def test_executor_rejects_unknown_method(self):
        original = self.ingest()["image"]["image_id"]
        res = self.service.apply_method(original, "../test", {})
        self.assertEqual(res["error"]["code"], "UNKNOWN_METHOD")

    def test_invalid_parameters(self):
        original = self.ingest()["image"]["image_id"]
        res = self.service.apply_method(original, "canny_edges", {"low_threshold": 200, "high_threshold": 100})
        self.assertEqual(res["error"]["code"], "INVALID_PARAM")
        res = self.service.apply_method(original, "blur", {"radius": float("nan")})
        self.assertEqual(res["error"]["code"], "INVALID_PARAM")

    def test_missing_reference_for_pair(self):
        original = self.ingest()["image"]["image_id"]
        result = self.service.apply_method(original, "match_orb", {})
        self.assertFalse(result["ok"])

    def test_rejects_path_traversal(self):
        for ident in ("../secret", "C:\\Windows\\win.ini", "00000000-0000-0000-0000-000000000001/../x", ""):
            with self.subTest(ident=ident):
                result = self.service.get_image_info(ident)
                self.assertEqual(result["error"]["code"], "INVALID_ID")
        self.assertEqual(list(Path(self.temp.name).iterdir()), [])

    def test_missing_image(self):
        missing = str(uuid.uuid4())
        self.assertEqual(self.service.get_image_info(missing)["error"]["code"], "IMAGE_NOT_FOUND")
        self.assertEqual(self.service.apply_method(missing, "blur")["error"]["code"], "IMAGE_NOT_FOUND")

    def test_png_alpha_export(self):
        original = self.ingest(sample_png("RGBA"))["image"]["image_id"]
        result = self.service.apply_method(original, "flip_horizontal")
        self.assertTrue(result["ok"], result)
        self.assertEqual(self.store.get_metadata(result["result_id"])["mime_type"], "image/png")
        self.assertEqual(self.store.load(result["result_id"]).getpixel((95, 0))[3], 135)

    def test_prune_removes_expired(self):
        identifier = self.ingest()["image"]["image_id"]
        image_path, metadata_path = self.store._paths(identifier)
        meta = json.loads(metadata_path.read_text("utf-8"))
        meta["created_at"] = 1000000
        metadata_path.write_text(json.dumps(meta), "utf-8")
        self.assertEqual(self.store.prune_older_than(3600), 1)
        self.assertFalse(image_path.exists())
        self.assertFalse(metadata_path.exists())

    def test_prune_rejects_invalid_period(self):
        with self.assertRaises(ValueError):
            self.store.prune_older_than(0)


if __name__ == "__main__":
    unittest.main()
