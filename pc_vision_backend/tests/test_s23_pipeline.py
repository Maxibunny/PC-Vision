"""Django integration tests. Use test DB and temporary private image storage."""
import io
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from vision.models import EditRun, EditStep, ImageVersion, PhotoProject
from vision.pipeline_queue import _claim, process_next_pipeline


class PipelineTests(TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        media = override_settings(MEDIA_ROOT=Path(self.temp.name))
        media.enable()
        self.addCleanup(media.disable)
        token = patch.dict(os.environ, {"PCVISION_PROJECT_TOKEN": ""})
        token.start()
        self.addCleanup(token.stop)
        self.client.defaults["HTTP_X_PCVISION_LOCAL"] = "1"
        self.project = self.create_project()
        self.url = f"/api/projects/{self.project['id']}/runs/"
        self.base = self.project["current_version_id"]

    def create_project(self):
        image = Image.new("RGB", (12, 12), (0, 0, 0))
        image.putpixel((0, 0), (255, 20, 30))
        stream = io.BytesIO()
        image.save(stream, "PNG")
        response = self.client.post("/api/projects/", {"image": SimpleUploadedFile(
            "test.png", stream.getvalue(), content_type="image/png"), "title": "Pipeline test"})
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def start(self, steps=None, base=None):
        if steps is None:
            steps = [{"method_id": "flip_horizontal"}, {"method_id": "flip_vertical"}]
        response = self.client.post(self.url, json.dumps({"steps": steps, "base_version_id": base or self.base}),
                                    content_type="application/json")
        return response

    def new_run(self):
        response = self.start()
        self.assertEqual(response.status_code, 202, response.content)
        return response.json()["id"]

    def status(self, run):
        response = self.client.get(self.url + run + "/")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def pixel(self, version, xy):
        obj = ImageVersion.objects.get(pk=version)
        with obj.asset.file.open("rb") as f, Image.open(f) as image:
            return image.getpixel(xy)

    def test_queue_real_pixels_history_and_original(self):
        run = self.new_run()
        self.assertEqual(self.status(run)["status"], "planned")
        self.assertTrue(process_next_pipeline())
        first = self.status(run)
        self.assertEqual(first["completed_steps"], 1)
        self.assertEqual(first["status"], "running")
        self.assertEqual(str(PhotoProject.objects.get(pk=self.project["id"]).current_version_id), self.base)
        self.assertTrue(process_next_pipeline())
        result = self.status(run)
        self.assertEqual(result["status"], "done")
        self.assertTrue(result["activated"])
        self.assertEqual(result["completed_steps"], 2)
        last = result["result_version_id"]
        self.assertEqual(result["steps"][1]["input_version_id"], first["result_version_id"])
        self.assertEqual(result["steps"][0]["input_version_id"], self.base)
        self.assertEqual(self.pixel(last, (11, 11)), (255, 20, 30))
        self.assertEqual(self.pixel(self.base, (0, 0)), (255, 20, 30))
        self.assertEqual(self.client.get(self.url).json()["runs"][0]["id"], run)
        self.assertFalse(process_next_pipeline())

    def test_resume_incomplete_step_without_duplicate_versions(self):
        run = self.new_run()
        claimed = _claim()  # Simulate process loss after durable claim.
        self.assertEqual(str(claimed[1]), run)
        self.assertTrue(process_next_pipeline())
        self.assertTrue(process_next_pipeline())
        self.assertEqual(EditStep.objects.filter(run_id=run).count(), 2)
        self.assertEqual(ImageVersion.objects.filter(project_id=self.project["id"]).count(), 3)
        self.assertEqual(self.status(run)["status"], "done")

    def test_cancel_preserves_completed_step(self):
        run = self.new_run()
        process_next_pipeline()
        response = self.client.post(self.url + run + "/cancel/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "cancelled")
        self.assertFalse(process_next_pipeline())
        self.assertEqual(self.status(run)["completed_steps"], 1)
        self.assertEqual(ImageVersion.objects.filter(project_id=self.project["id"]).count(), 2)
        self.assertEqual(str(PhotoProject.objects.get(pk=self.project["id"]).current_version_id), self.base)

    def test_cancel_during_processing_discards_result(self):
        run = self.new_run()
        from vision.core.executor import execute
        def cancel_and_execute(*args, **kwargs):
            self.client.post(self.url + run + "/cancel/")
            return execute(*args, **kwargs)
        with patch("vision.pipeline_queue.execute", side_effect=cancel_and_execute):
            self.assertTrue(process_next_pipeline())
        self.assertEqual(self.status(run)["status"], "cancelled")
        self.assertEqual(ImageVersion.objects.filter(project_id=self.project["id"]).count(), 1)

    def test_failure_keeps_first_step_and_does_not_activate(self):
        run = self.new_run()
        process_next_pipeline()
        with patch("vision.pipeline_queue.execute", side_effect=ValueError("test failure")):
            process_next_pipeline()
        data = self.status(run)
        self.assertEqual(data["status"], "failed")
        self.assertEqual(data["completed_steps"], 1)
        self.assertEqual(data["steps"][1]["status"], "failed")
        self.assertEqual(str(PhotoProject.objects.get(pk=self.project["id"]).current_version_id), self.base)

    def test_concurrent_manual_version_is_not_overwritten(self):
        run = self.new_run()
        process_next_pipeline()
        response = self.client.post(f"/api/projects/{self.project['id']}/apply/", json.dumps({
            "method_id": "flip_vertical"}), content_type="application/json")
        self.assertEqual(response.status_code, 201, response.content)
        manual = response.json()["current_version_id"]
        process_next_pipeline()
        self.assertFalse(self.status(run)["activated"])
        self.assertEqual(str(PhotoProject.objects.get(pk=self.project["id"]).current_version_id), manual)

    def test_invalid_and_cross_project_requests(self):
        self.assertEqual(self.start([{"method_id": "bad"}]).status_code, 400)
        other = self.create_project()
        self.assertEqual(self.start(base=other["current_version_id"]).status_code, 404)
        self.assertEqual(EditRun.objects.count(), 0)

    def test_local_access_and_project_isolation(self):
        run = self.new_run()
        self.assertEqual(self.client.get(self.url + run + "/", REMOTE_ADDR="192.0.2.4").status_code, 403)
        other = self.create_project()
        self.assertEqual(self.client.get(f"/api/projects/{other['id']}/runs/{run}/").status_code, 404)

    def test_delete_blocked_until_cancelled(self):
        run = self.new_run()
        detail = f"/api/projects/{self.project['id']}/"
        self.assertEqual(self.client.delete(detail).status_code, 409)
        self.client.post(self.url + run + "/cancel/")
        self.assertEqual(self.client.delete(detail).status_code, 200)
        self.assertFalse(EditRun.objects.filter(pk=run).exists())
