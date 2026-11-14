"""S15 signed proposal and upload digest contracts; run with Django on Windows."""
import io
import importlib.util
import os
import unittest
from unittest.mock import patch

from PIL import Image

DJANGO = importlib.util.find_spec("django") is not None
if DJANGO:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
    import django
    django.setup()
    from django.test import Client, SimpleTestCase
    from django.core import signing
    from django.core.files.uploadedfile import SimpleUploadedFile
else:
    Client = None
    SimpleTestCase = unittest.TestCase


@unittest.skipUnless(DJANGO, "Django not installed in the build container")
class S15AgentHttpTests(SimpleTestCase):
    def setUp(self):
        # The standalone unittest runner does not add Django's 'testserver' host.
        self.client = Client(HTTP_HOST='127.0.0.1')
        self.data = io.BytesIO()
        Image.new("RGB", (70, 50), "green").save(self.data, format="PNG")

    def photo(self, altered=False):
        if not altered:
            raw = self.data.getvalue()
        else:
            buf = io.BytesIO()
            Image.new("RGB", (70, 50), "blue").save(buf, format="PNG")
            raw = buf.getvalue()
        return SimpleUploadedFile("img.png", raw, content_type="image/png")

    def plan(self):
        async def proposed(*args, **kwargs):
            return {"tool_name": "cv_gaussian_filter", "method_id": "gaussian_filter",
                    "parameters": {"kernel_size":5,"sigma":1.5,"strength":1.0},
                    "name_ru": "Gaussian", "category": "Размытие и шум",
                    "reason": "Шум", "confidence":0.8, "candidate_count":7}
        with patch("vision.ai.agent_views.propose", proposed):
            return self.client.post("/api/ai/agent/plan/", {"image": self.photo(), "prompt": "Размой"})

    def test_plan_never_executes(self):
        with patch("vision.ai.agent_views.perform") as perform:
            resp = self.plan()
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["requires_confirmation"])
        self.assertEqual(resp.json()["executed_tools"], [])
        perform.assert_not_called()

    def test_signed_token_contains_digests(self):
        resp = self.plan()
        data = signing.loads(resp.json()["plan_token"], salt="pcvision.s15.agent.confirmed.v1")
        self.assertIn("sha256_a", data)
        self.assertIsNone(data["sha256_b"])
        self.assertEqual(data["method_id"], "gaussian_filter")

    def test_execute_denies_missing_token(self):
        response = self.client.post("/api/ai/agent/execute/", {"image":self.photo()})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_PLAN")

    def test_execute_denies_tampered_token(self):
        token = self.plan().json()["plan_token"] + "tampered"
        response = self.client.post("/api/ai/agent/execute/", {
            "plan_token": token, "image": self.photo()})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_PLAN")

    def test_execute_denies_changed_image(self):
        token = self.plan().json()["plan_token"]
        response = self.client.post("/api/ai/agent/execute/", {
            "plan_token": token, "image": self.photo(altered=True)})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "IMAGE_CHANGED")

    def test_execute_denies_unrequested_photo_b(self):
        token = self.plan().json()["plan_token"]
        response = self.client.post("/api/ai/agent/execute/", {
            "plan_token": token, "image": self.photo(), "reference_image": self.photo()})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "IMAGE_CHANGED")

    def test_execute_performs_only_after_confirmation(self):
        async def performed(*args, **kwargs):
            return {"result_id":"abc", "tool_name":"cv_gaussian_filter",
                    "result_image":"data:image/png;base64,iVBORw0K", "method_id":"gaussian_filter",
                    "downscaled":False,"original_size":[70,50],"working_size":[70,50]}
        token = self.plan().json()["plan_token"]
        with patch("vision.ai.agent_views.perform", performed):
            response = self.client.post("/api/ai/agent/execute/", {
                "plan_token": token, "image": self.photo()})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["executed_tools"], ["cv_gaussian_filter"])
        self.assertTrue(response.json()["image_processed"])

    def test_plan_requires_photo(self):
        response = self.client.post("/api/ai/agent/plan/", {"prompt":"Улучши"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_IMAGE")

if __name__ == "__main__":
    unittest.main()
