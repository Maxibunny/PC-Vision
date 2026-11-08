"""API-интеграция: запускать `python manage.py test vision`."""
import base64
import io
from PIL import Image
from django.test import SimpleTestCase
from django.urls import reverse


class TestHttpApi(SimpleTestCase):
    def make_image(self):
        file = io.BytesIO()
        Image.new("RGB", (16, 16), (80, 120, 160)).save(file, format="PNG")
        file.seek(0)
        file.name = "sample.png"
        return file

    def test_health(self):
        response = self.client.get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_catalog(self):
        response = self.client.get("/api/methods/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["count"], len(data["methods"]))
        self.assertIn("gamma_correction", {m["method_id"] for m in data["methods"]})
        self.assertIn("crop", {m["method_id"] for m in data["methods"]})
        self.assertIn("grayscale_custom_weights", {m["method_id"] for m in data["methods"]})

    def test_no_shutdown_endpoint(self):
        self.assertEqual(self.client.post("/api/shutdown/").status_code, 404)

    def test_legacy_all_methods(self):
        from vision.core.registry import METHODS
        for spec in METHODS:
            with self.subTest(method=spec.method_id):
                response = self.client.post("/api/process-image/", {
                    "image": self.make_image(), "method": spec.method_id
                })
                self.assertEqual(response.status_code, 200, response.content[:250])
                result = response.json()
                self.assertEqual(result["method"], spec.method_id)
                self.assertTrue(result["original"].startswith("data:image/jpeg;base64,"))
                self.assertTrue(result["processed"].startswith("data:image/jpeg;base64,"))
                self.assertGreater(len(base64.b64decode(result["processed"].split(",", 1)[1])), 0)

    def test_missing_file(self):
        response = self.client.post("/api/process-image/", {"method": "blur"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_IMAGE")

    def test_invalid_parameters(self):
        response = self.client.post("/api/process-image/", {
            "image": self.make_image(), "method": "blur", "radius": "nan"
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_PARAM")
        self.assertNotIn("traceback", response.json())

    def test_unknown_method(self):
        response = self.client.post("/api/process-image/", {
            "image": self.make_image(), "method": "undefined"
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "UNKNOWN_METHOD")

    def test_wrong_http_method(self):
        self.assertEqual(self.client.get("/api/process-image/").status_code, 405)

    def test_text_not_image(self):
        text = io.BytesIO(b"hello")
        text.name = "bad.png"
        response = self.client.post("/api/process-image/", {
            "image": text, "method": "blur"
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_IMAGE")


    def test_crop_ranges_are_checked_at_http_boundary(self):
        response = self.client.post("/api/process-image/", {
            "image": self.make_image(), "method": "crop", "left": "70", "right": "20"
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_PARAM")

    def test_percent_crop_smaller_image_via_api(self):
        response = self.client.post("/api/process-image/", {
            "image": self.make_image(), "method": "crop",
            "left": "25", "right": "75", "top": "25", "bottom": "75"
        })
        self.assertEqual(response.status_code, 200)
        data = base64.b64decode(response.json()["processed"].split(",", 1)[1])
        with Image.open(io.BytesIO(data)) as result:
            self.assertEqual(result.size, (8, 8))
