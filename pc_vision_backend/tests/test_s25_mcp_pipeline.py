"""Real CV/storage, injected MCP-shaped client. Real HTTP tested by S25_SMOKE.cmd."""
import asyncio
import base64
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import numpy as np

from pcvision_mcp.storage import MCPImageStore, MCPImageError, MAX_TRANSFER_BYTES
from pcvision_mcp.service import MCPService
from vision.core.registry import REGISTRY, validate_parameters
from vision.pipeline_mcp import execute_mcp, digest, PipelineMCPError, choose_call


def schema(*keys, required=()):
    return {"properties": {k: {} for k in keys}, "required": list(required)}


class ServiceClient:
    """Not a wire implementation: calls real MCPService behind tool-shaped API."""
    def __init__(self, store):
        self.service = MCPService(store)
        self.calls = []
        self.fail_on = None
        self.corrupt_download = False
        self.old_server = False

    async def list_tools(self):
        mapping = {"ingest_image": schema("image_base64", "mime_type", "sha256", *([] if self.old_server else ["pipeline"])),
                   "apply_cv_method": schema("image_id", "method_id", "parameters", required=("image_id", "method_id")),
                   "get_result_image": schema("image_id")}
        for k, item in REGISTRY.items():
            keys = [p.key for p in item.parameters]
            if k == "canny_edges": keys = ["low_threshold", "high_threshold", "blur_size"]
            mapping["cv_" + k] = schema("image_id", *keys, required=("image_id",))
        return [{"name": k, "input_schema": v} for k, v in mapping.items()]

    async def call_tool(self, name, arguments):
        self.calls.append(name)
        if name == self.fail_on:
            return {"ok": False, "error": {"code": "TEST"}}
        if name == "ingest_image":
            return self.service.ingest_image(**arguments)
        if name == "get_result_image":
            out = self.service.get_result_image(**arguments)
            if self.corrupt_download:
                out["image"]["image_base64"] = base64.b64encode(b"corrupt").decode()
            return out
        if name == "apply_cv_method":
            return self.service.apply_method(**arguments)
        return self.service.apply_method(arguments["image_id"], name[3:], {k: v for k, v in arguments.items() if k != "image_id"})


def png(image):
    out = io.BytesIO(); image.save(out, "PNG"); return out.getvalue()


class PipelineTransportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.store = MCPImageStore(Path(self.temp.name))
        self.client = ServiceClient(self.store)
        self.image = Image.new("RGB", (12, 12), (0, 0, 0))
        self.image.putpixel((0, 0), (255, 20, 30))
        self.raw = png(self.image)

    def run_step(self, raw=None, method="flip_horizontal", params=None, sha=None):
        raw = self.raw if raw is None else raw
        return asyncio.run(execute_mcp(raw, "image/png", sha or digest(raw), method, params or {}, client=self.client, store=self.store))

    def test_two_lossless_steps_base64_and_cleanup(self):
        first, size, trace = self.run_step()
        second, _, trace2 = self.run_step(first, "flip_vertical")
        self.assertEqual(size, (12, 12))
        self.assertEqual(Image.open(io.BytesIO(second)).getpixel((11, 11)), (255, 20, 30))
        self.assertEqual(Image.open(io.BytesIO(self.raw)).getpixel((0, 0)), (255, 20, 30))
        self.assertEqual(trace["input_transport"], "mcp_base64")
        self.assertEqual(trace["output_transport"], "mcp_base64")
        self.assertEqual(trace["tool"], "cv_flip_horizontal")
        self.assertEqual(trace["output_sha256"], trace2["input_sha256"])
        self.assertEqual(self.client.calls, ["ingest_image", "cv_flip_horizontal", "get_result_image", "ingest_image", "cv_flip_vertical", "get_result_image"])
        self.assertEqual(list(self.store.base.iterdir()), [])

    def test_large_input_and_output_private_uuid_no_downscale(self):
        data = np.random.default_rng(4).integers(0, 256, (1500, 1500, 3), dtype=np.uint8)
        raw = png(Image.fromarray(data))
        self.assertGreater(len(raw), MAX_TRANSFER_BYTES)
        out, size, trace = self.run_step(raw)
        self.assertEqual(size, (1500, 1500))
        self.assertEqual(trace["input_transport"], "private_uuid")
        self.assertEqual(trace["output_transport"], "private_uuid")
        self.assertEqual(self.client.calls, ["cv_flip_horizontal"])
        np.testing.assert_array_equal(np.asarray(Image.open(io.BytesIO(out))), data[:, ::-1])
        self.assertEqual(list(self.store.base.iterdir()), [])

    def test_large_pixel_count_even_when_small_bytes(self):
        raw = png(Image.new("RGB", (1500, 1500), (23, 50, 80)))
        self.assertLess(len(raw), MAX_TRANSFER_BYTES)
        _, size, trace = self.run_step(raw)
        self.assertEqual(size, (1500, 1500))
        self.assertEqual(trace["input_transport"], "private_uuid")
        self.assertEqual(trace["output_transport"], "mcp_base64")

    def test_legacy_canny_preserves_all_parameters(self):
        _, _, trace = self.run_step(method="canny_edges", params={"aperture_size": 5, "l2_gradient": True})
        self.assertEqual(trace["tool"], "apply_cv_method")
        self.assertIn("apply_cv_method", self.client.calls)

    def test_mcp_error_has_no_local_fallback(self):
        self.client.fail_on = "cv_flip_horizontal"
        with self.assertRaises(PipelineMCPError): self.run_step()
        self.assertEqual(self.client.calls, ["ingest_image", "cv_flip_horizontal"])
        self.assertEqual(list(self.store.base.iterdir()), [])

    def test_corrupt_download_rejected_and_cleanup(self):
        self.client.corrupt_download = True
        with self.assertRaises(PipelineMCPError): self.run_step()
        self.assertEqual(list(self.store.base.iterdir()), [])

    def test_wrong_source_checksum_rejected_before_call(self):
        with self.assertRaises(PipelineMCPError): self.run_step(sha="0" * 64)
        self.assertEqual(self.client.calls, [])

    def test_old_server_rejected(self):
        self.client.old_server = True
        with self.assertRaisesRegex(PipelineMCPError, "S25"): self.run_step()
        self.assertEqual(self.client.calls, [])

    def test_legacy_upload_not_deleted_by_pipeline_release(self):
        meta = self.store.ingest_base64(base64.b64encode(self.raw).decode(), "image/png")
        with self.assertRaises(MCPImageError): self.store.release_pipeline(meta["image_id"])
        self.assertEqual(self.store.get_metadata(meta["image_id"])["kind"], "upload")

    def test_missing_named_schema_fails(self):
        with self.assertRaises(PipelineMCPError): choose_call({}, "flip_horizontal", {}, "id")

    def test_rgba_preserved(self):
        img = Image.new("RGBA", (12, 12), (5, 10, 15, 40))
        img.putpixel((0, 0), (20, 30, 40, 100))
        out, _, _ = self.run_step(png(img))
        self.assertEqual(Image.open(io.BytesIO(out)).getpixel((11, 0)), (20, 30, 40, 100))
