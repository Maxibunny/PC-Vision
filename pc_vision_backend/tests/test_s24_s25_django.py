"""Test database only; protocol transport itself is checked separately."""
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from django.test import TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from vision.models import EditRun, ImageVersion
from vision.pipeline_queue import process_next_pipeline
from vision.pipeline_mcp import PipelineMCPError


class ProjectMCPTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        media = override_settings(MEDIA_ROOT=Path(temp.name)); media.enable(); self.addCleanup(media.disable)
        env = patch.dict(os.environ, {"PCVISION_PROJECT_TOKEN": ""}); env.start(); self.addCleanup(env.stop)
        self.client.defaults["HTTP_X_PCVISION_LOCAL"] = "1"
        img = Image.new("RGB", (640, 320), (17, 52, 100)); img.putpixel((0, 0), (255, 30, 5))
        out = io.BytesIO(); img.save(out, "PNG"); self.raw = out.getvalue()
        response = self.client.post("/api/projects/", {"image": SimpleUploadedFile("source.png", self.raw, content_type="image/png")})
        self.assertEqual(response.status_code, 201, response.content)
        self.project = response.json(); self.base = self.project["current_version_id"]
        self.url = f"/api/projects/{self.project['id']}/"

    def start(self, backend="mcp"):
        return self.client.post(self.url + "runs/", json.dumps({"execution_backend": backend,
            "steps": [{"method_id": "flip_horizontal"}]}), content_type="application/json")

    def test_preview_is_bounded_and_original_exact(self):
        url = self.url + f"versions/{self.base}/image/"
        response = self.client.get(url + "?preview=256")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (256, 128))
        self.assertEqual(b"".join(self.client.get(url).streaming_content), self.raw)
        self.assertEqual(self.client.get(url + "?preview=1").status_code, 400)
        self.assertEqual(self.client.get(url + "?preview=256", REMOTE_ADDR="192.0.2.4").status_code, 403)
        v = self.client.get(self.url).json()["versions"][0]
        self.assertEqual(v["sha256"], hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(v["content_type"], "image/png")

    def test_mcp_route_commits_trace_with_output(self):
        response = self.start(); self.assertEqual(response.status_code, 202)
        rid = response.json()["id"]
        img = Image.open(io.BytesIO(self.raw)).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        out = io.BytesIO(); img.save(out, "PNG"); output = out.getvalue()
        trace = {"backend": "mcp", "tool": "cv_flip_horizontal", "output_sha256": hashlib.sha256(output).hexdigest()}
        with patch("vision.pipeline_queue.run_mcp", return_value=(output, img.size, trace)) as call, patch("vision.pipeline_queue.execute") as local:
            self.assertTrue(process_next_pipeline()); local.assert_not_called()
            self.assertEqual(call.call_args.args[0], self.raw)
        state = self.client.get(self.url + f"runs/{rid}/").json()
        self.assertEqual(state["execution_backend"], "mcp")
        self.assertEqual(state["status"], "done")
        self.assertEqual(state["steps"][0]["execution_trace"], trace)
        self.assertEqual(state["steps"][0]["output_version"]["sha256"], trace["output_sha256"])
        self.assertEqual(ImageVersion.objects.filter(project_id=self.project["id"]).count(), 2)

    def test_mcp_failure_cannot_fallback(self):
        rid = self.start().json()["id"]
        with patch("vision.pipeline_queue.run_mcp", side_effect=PipelineMCPError("unavailable")), patch("vision.pipeline_queue.execute") as local:
            process_next_pipeline(); local.assert_not_called()
        state = self.client.get(self.url + f"runs/{rid}/").json()
        self.assertEqual(state["status"], "failed")
        self.assertIn("MCP", state["error"])
        self.assertEqual(ImageVersion.objects.filter(project_id=self.project["id"]).count(), 1)

    def test_invalid_backend_rejected(self):
        self.assertEqual(self.start("fallback").status_code, 400)
        self.assertEqual(EditRun.objects.count(), 0)
