"""Runs with Django installed on Windows; deliberately skipped without Django."""
import importlib.util
import io
import os
import unittest
from PIL import Image


@unittest.skipUnless(importlib.util.find_spec("django"), "Django not installed in this environment")
class ComparisonHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
        import django
        django.setup()
        from django.test import Client
        from django.core.files.uploadedfile import SimpleUploadedFile
        cls.client = Client(HTTP_HOST="127.0.0.1")
        cls.Upload = SimpleUploadedFile

    @staticmethod
    def payload(color=(10, 20, 30), size=(64, 64)):
        file = io.BytesIO()
        Image.new("RGB", size, color).save(file, "PNG")
        return file.getvalue()

    def post(self, method, secondary=True, color=(10, 20, 30), size=(64, 64), **kwargs):
        data = {"method": method,
                "image": self.Upload("a.png", self.payload(), "image/png")}
        if secondary:
            data["reference_image"] = self.Upload("b.png", self.payload(color, size), "image/png")
        data.update(kwargs)
        return self.client.post("/api/process-image/", data)

    def test_metrics_exposed_as_structured_json(self):
        result = self.post("compare_quality")
        self.assertEqual(result.status_code, 200, result.content[:200])
        self.assertEqual(result.json()["comparison"]["mse"], 0)
        self.assertIsNone(result.json()["comparison"]["psnr_db"])

    def test_difference_heatmap_is_png(self):
        result = self.post("difference_heatmap", color=(20, 30, 40))
        self.assertEqual(result.status_code, 200, result.content[:200])
        self.assertTrue(result.json()["processed"].startswith("data:image/png;base64,"))
        self.assertGreater(result.json()["comparison"]["mse"], 0)

    def test_missing_b(self):
        result = self.post("compare_quality", secondary=False)
        self.assertEqual(result.status_code, 400)
        self.assertEqual(result.json()["code"], "MISSING_SECOND_IMAGE")

    def test_mismatching_size_is_422(self):
        result = self.post("compare_quality", size=(65, 64))
        self.assertEqual(result.status_code, 422)
        self.assertEqual(result.json()["code"], "COMPARISON_SIZE_MISMATCH")

if __name__ == "__main__":
    unittest.main()
