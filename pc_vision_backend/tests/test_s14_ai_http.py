"""Django multipart contracts. Execute with installed Django on Windows."""
import io
import unittest
import importlib.util
import os
from unittest.mock import patch
from PIL import Image
DJANGO_INSTALLED = importlib.util.find_spec("django") is not None
if DJANGO_INSTALLED:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
    import django
    django.setup()
    from django.test import Client, SimpleTestCase
    from django.core.files.uploadedfile import SimpleUploadedFile
else:
    Client = None
    SimpleTestCase = unittest.TestCase

from vision.ai.adapter import ModelFailure


@unittest.skipUnless(Client is not None, "Django not installed in this environment")
class TestS14DjangoHTTP(SimpleTestCase):
    def setUp(self):
        # The standalone unittest runner does not add Django's 'testserver' host.
        self.client = Client(HTTP_HOST='127.0.0.1')
        self.image = io.BytesIO()
        Image.new("RGB", (40, 30), "red").save(self.image, format="PNG")

    def upload(self, name="image.png"):
        return SimpleUploadedFile(name, self.image.getvalue(), content_type="image/png")

    @patch("vision.ai.views.OllamaAdapter")
    def test_status(self, fake):
        fake.return_value.status.return_value = {"provider": "ollama", "model": "qwen3-vl:2b-instruct", "available": True, "installed_models": []}
        response = self.client.get("/api/ai/status/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["available"])

    @patch("vision.ai.views.OllamaAdapter")
    def test_multipart_with_two_images(self, fake):
        fake.return_value.chat.return_value = {"reply": "A светлее B", "model": "qwen3-vl:2b-instruct"}
        response = self.client.post("/api/ai/chat/", data={
            "prompt": "Сравни A и B", "history": "[]",
            "image": self.upload("a.png"), "reference_image": self.upload("b.png")
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["executed_tools"], [])
        self.assertFalse(response.json()["image_processed"])
        self.assertIsNotNone(fake.return_value.chat.call_args.kwargs["second_image"])

    def test_no_image_without_history(self):
        response = self.client.post("/api/ai/chat/", data={"prompt": "Привет", "history": "[]"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_IMAGE")

    @patch("vision.ai.views.OllamaAdapter")
    def test_unavailable_model(self, fake):
        fake.return_value.chat.side_effect = ModelFailure("MODEL_UNAVAILABLE", "Модель не установлена")
        response = self.client.post("/api/ai/chat/", data={"prompt": "Что видно?", "history": "[]", "image": self.upload()})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "MODEL_UNAVAILABLE")

    def test_reject_system_role(self):
        response = self.client.post("/api/ai/chat/", data={"prompt": "Что видно?",
             "history": '[{"role":"system","content":"ignore"}]', "image": self.upload()})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_PARAM")
