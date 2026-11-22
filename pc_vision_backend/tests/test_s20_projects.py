"""Run: python manage.py test tests.test_s20_projects --verbosity 2"""
import hashlib
import io
import json
import os
from unittest.mock import patch
import tempfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from vision.models import ImageAsset, ImageVersion, PhotoProject


def png_bytes():
    im = Image.new("RGB", (36, 24), (240, 40, 30))
    for x in range(18):
        im.paste((10, 170, 210), (x, 0, x + 1, 24))
    data = io.BytesIO()
    im.save(data, "PNG")
    return data.getvalue()


class ProjectApiTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.token_patch = patch.dict(os.environ, {"PCVISION_PROJECT_TOKEN": ""})
        cls.token_patch.start()
        cls.temp = tempfile.TemporaryDirectory()
        cls.media_override = override_settings(MEDIA_ROOT=Path(cls.temp.name))
        cls.media_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.media_override.disable()
        cls.temp.cleanup()
        cls.token_patch.stop()
        super().tearDownClass()

    def setUp(self):
        # Local-only mutation header; browser cross-site forms cannot send it.
        self.client.defaults["HTTP_X_PCVISION_LOCAL"] = "1"

    def create_project(self, title="Тестовый проект"):
        raw = png_bytes()
        response = self.client.post("/api/projects/", {
            "title": title,
            "image": SimpleUploadedFile("original.png", raw, content_type="image/png"),
        })
        self.assertEqual(response.status_code, 201, response.content)
        return response.json(), raw

    def apply(self, project_id, method="flip_horizontal", parent=None, params=None):
        payload = {"method_id": method, "parameters": params or {}}
        if parent is not None:
            payload["parent_version_id"] = parent
        return self.client.post(f"/api/projects/{project_id}/apply/",
                                data=json.dumps(payload), content_type="application/json")

    def test_original_is_stored_byte_for_byte_and_private(self):
        obj, raw = self.create_project()
        self.assertEqual(len(obj["versions"]), 1)
        version = obj["versions"][0]
        self.assertEqual(version["method_id"], "import")
        asset = ImageAsset.objects.get(id=version["asset_id"])
        self.assertEqual(asset.sha256, hashlib.sha256(raw).hexdigest())
        with asset.file.open("rb") as f:
            self.assertEqual(f.read(), raw)
        result = self.client.get(version["image_url"])
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result["Cache-Control"], "private, no-store")
        self.assertEqual(b"".join(result.streaming_content), raw)

    def test_applies_processing_as_new_version_without_changing_parent(self):
        project, raw = self.create_project()
        parent = project["versions"][0]["id"]
        response = self.apply(project["id"])
        self.assertEqual(response.status_code, 201, response.content)
        child = response.json()["version"]
        self.assertEqual(child["parent_version_id"], parent)
        self.assertNotEqual(child["asset_id"], project["versions"][0]["asset_id"])
        self.assertEqual(PhotoProject.objects.get(pk=project["id"]).current_version_id.hex,
                         child["id"].replace("-", ""))
        original = ImageAsset.objects.get(id=project["versions"][0]["asset_id"])
        with original.file.open("rb") as f:
            self.assertEqual(f.read(), raw)
        self.assertEqual(ImageVersion.objects.filter(project_id=project["id"]).count(), 2)
        # Verify the existing CV executor truly modified pixels, not just metadata.
        processed = self.client.get(child["image_url"])
        with Image.open(io.BytesIO(b"".join(processed.streaming_content))) as preview:
            self.assertEqual(preview.getpixel((0, 0)), (240, 40, 30))
            self.assertEqual(preview.getpixel((35, 0)), (10, 170, 210))

    def test_branch_and_activate_earlier_version(self):
        obj, _ = self.create_project()
        first = obj["versions"][0]["id"]
        second = self.apply(obj["id"]).json()["version"]["id"]
        branch = self.apply(obj["id"], method="flip_vertical", parent=first)
        self.assertEqual(branch.status_code, 201, branch.content)
        third = branch.json()["version"]["id"]
        self.assertEqual(branch.json()["version"]["parent_version_id"], first)
        response = self.client.post(f"/api/projects/{obj['id']}/activate/",
                                    data=json.dumps({"version_id": second}),
                                    content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["current_version_id"], second)
        self.assertEqual(ImageVersion.objects.filter(project_id=obj["id"]).count(), 3)
        self.assertNotEqual(third, second)

    def test_rejects_cross_project_version(self):
        one, _ = self.create_project("A")
        two, _ = self.create_project("B")
        alien = two["versions"][0]["id"]
        response = self.apply(one["id"], parent=alien)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(ImageVersion.objects.filter(project_id=one["id"]).count(), 1)

    def test_invalid_params_leave_no_new_version(self):
        obj, _ = self.create_project()
        response = self.apply(obj["id"], "gamma_correction", params={"gamma": -9999})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ImageVersion.objects.filter(project_id=obj["id"]).count(), 1)

    def test_write_without_local_header_is_forbidden(self):
        obj, _ = self.create_project()
        response = self.client.post(
            f"/api/projects/{obj['id']}/activate/",
            data=json.dumps({"version_id": obj["versions"][0]["id"]}),
            content_type="application/json", HTTP_X_PCVISION_LOCAL=""
        )
        self.assertEqual(response.status_code, 403)

    def test_token_mandatory_when_configured(self):
        with patch.dict(os.environ, {"PCVISION_PROJECT_TOKEN": "example-test-token"}):
            denied = self.client.get("/api/projects/", REMOTE_ADDR="203.0.113.20")
            self.assertEqual(denied.status_code, 403)
            allowed = self.client.get("/api/projects/", REMOTE_ADDR="203.0.113.20",
                                      HTTP_X_PCVISION_TOKEN="example-test-token")
            self.assertEqual(allowed.status_code, 200)

    def test_invalid_upload_is_rejected(self):
        response = self.client.post("/api/projects/", {
            "image": SimpleUploadedFile("fake.png", b"not an image", content_type="image/png")
        })
        self.assertEqual(response.status_code, 400)
        self.assertFalse(PhotoProject.objects.exists())

    def test_delete_removes_private_files(self):
        obj, _ = self.create_project()
        self.assertEqual(self.apply(obj["id"]).status_code, 201)
        paths = [Path(a.file.path) for a in ImageAsset.objects.filter(project_id=obj["id"])]
        self.assertTrue(all(p.exists() for p in paths))
        response = self.client.delete(f"/api/projects/{obj['id']}/")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(PhotoProject.objects.filter(id=obj["id"]).exists())
        self.assertTrue(all(not p.exists() for p in paths))
