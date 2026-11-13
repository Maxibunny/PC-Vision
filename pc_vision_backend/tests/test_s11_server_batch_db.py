"""Run with migrations and an isolated Django test database:
PCVISION_RUN_DB_TESTS=1 python manage.py test tests.test_s11_server_batch_db -v 2

Normal `unittest discover` skips this Django-specific integration suite.
"""
import importlib.util
import io
import os
import tempfile
import unittest

from PIL import Image

DJANGO_INSTALLED = importlib.util.find_spec("django") is not None
if DJANGO_INSTALLED:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
    import django
    django.setup()
    from django.test import TestCase, override_settings
    from django.core.files.uploadedfile import SimpleUploadedFile
else:
    TestCase = unittest.TestCase


@unittest.skipUnless(DJANGO_INSTALLED and os.getenv("PCVISION_RUN_DB_TESTS") == "1",
                     "Requires Django + isolated manage.py test database")
class ServerBatchDatabaseTests(TestCase):
    def setUp(self):
        from django.test import Client
        self.client = Client(HTTP_HOST="127.0.0.1")
        self.storage = tempfile.TemporaryDirectory()
        self.override = override_settings(MEDIA_ROOT=self.storage.name)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        self.storage.cleanup()

    def photo(self, name="sample.png", color=(30, 100, 140)):
        stream = io.BytesIO()
        Image.new("RGB", (64, 48), color).save(stream, "PNG")
        return SimpleUploadedFile(name, stream.getvalue(), "image/png")

    def create(self, method="grayscale_weighted", images=None, parameters="{}"):
        if images is None:
            images = [self.photo("a.png"), self.photo("b.png", (70, 50, 10))]
        return self.client.post("/api/batches/", {"images": images, "method": method,
                                                   "parameters": parameters})

    def test_create_worker_poll_zip(self):
        import zipfile
        from vision.batch_queue import process_next_task
        response = self.create()
        self.assertEqual(response.status_code, 201, response.content[:300])
        job_id = response.json()["id"]
        self.assertEqual(response.json()["total"], 2)
        self.assertEqual(response.json()["status"], "queued")
        self.assertTrue(process_next_task())
        self.assertTrue(process_next_task())
        self.assertFalse(process_next_task())
        status = self.client.get(f"/api/batches/{job_id}/").json()
        self.assertEqual(status["saved"], 2)
        self.assertEqual(status["status"], "completed")
        result = self.client.get(f"/api/batches/{job_id}/download/")
        self.assertEqual(result.status_code, 200)
        raw = b"".join(result.streaming_content)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertEqual(sorted(z.namelist()), ["manifest.json", "results/image_01.jpg", "results/image_02.jpg"])

    def test_cancel_then_retry(self):
        from vision.batch_queue import process_next_task
        response = self.create()
        self.assertEqual(response.status_code, 201)
        job = response.json()["id"]
        cancelled = self.client.post(f"/api/batches/{job}/cancel/").json()
        self.assertEqual(cancelled["cancelled"], 2)
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertFalse(process_next_task())
        retried = self.client.post(f"/api/batches/{job}/retry/").json()
        self.assertEqual(retried["requeued"], 2)
        self.assertEqual(retried["status"], "queued")
        self.assertTrue(process_next_task())
        self.assertTrue(process_next_task())

    def test_unsupported_pair_and_invalid_parameters_rejected(self):
        response = self.create(method="compare_quality")
        self.assertEqual(response.status_code, 400)
        response = self.create(method="resize", parameters='{"width": "bad"}')
        self.assertEqual(response.status_code, 400)

    def test_invalid_photo_does_not_create_job(self):
        from vision.models import BatchJob
        upload = SimpleUploadedFile("bad.jpg", b"definitely not an image", "image/jpeg")
        result = self.create(images=[upload])
        self.assertEqual(result.status_code, 400)
        self.assertEqual(BatchJob.objects.count(), 0)

    def test_limits_and_malformed_json(self):
        self.assertEqual(self.create(images=[self.photo(str(x)+".png") for x in range(13)]).status_code, 400)
        self.assertEqual(self.create(parameters='not JSON').status_code, 400)
        self.assertEqual(self.create(images=[]).status_code, 400)

    def test_resume_claims_interrupted_task(self):
        from vision.batch_queue import process_next_task, requeue_interrupted_tasks
        from vision.models import BatchTask
        response = self.create(images=[self.photo()])
        task = BatchTask.objects.get(job_id=response.json()["id"])
        BatchTask.objects.filter(pk=task.pk).update(status="running")
        self.assertEqual(requeue_interrupted_tasks(), 1)
        self.assertTrue(process_next_task())
        task.refresh_from_db()
        self.assertEqual(task.status, "saved")

    def test_zero_results_zip_returns_409(self):
        job = self.create().json()["id"]
        response = self.client.get(f"/api/batches/{job}/download/")
        self.assertEqual(response.status_code, 409)

    def test_worker_preserves_transparency(self):
        from vision.batch_queue import process_next_task
        from vision.models import BatchTask
        stream = io.BytesIO()
        Image.new("RGBA", (64, 48), (70, 130, 230, 55)).save(stream, format="PNG")
        job = self.create(method="flip_horizontal", images=[SimpleUploadedFile("rgba.png", stream.getvalue(), "image/png")]).json()["id"]
        self.assertTrue(process_next_task())
        task = BatchTask.objects.get(job_id=job)
        self.assertTrue(task.result.name.endswith(".png"))
        task.result.open("rb")
        try:
            with Image.open(task.result) as result:
                self.assertIn("A", result.getbands())
                self.assertEqual(result.getpixel((0, 0))[3], 55)
        finally:
            task.result.close()


if __name__ == "__main__":
    unittest.main()
