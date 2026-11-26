"""S25 storage hotfix: exercise the old integrity contract without replacing audit tests."""
import base64
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import uuid

from PIL import Image
from pcvision_mcp.storage import MCPImageStore, MCPImageError, MAX_TRANSFER_BYTES
from pcvision_mcp.service import MCPService


class StorageRegressionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = MCPImageStore(Path(temp.name))
        buf = io.BytesIO()
        Image.new('RGB', (20, 20), (20, 50, 140)).save(buf, 'PNG')
        self.raw = buf.getvalue()
        self.id = self.upload()
        self.image, self.metadata = self.store._paths(self.id)
        self.original = json.loads(self.metadata.read_text('utf-8'))

    def upload(self):
        return self.store.ingest_base64(base64.b64encode(self.raw).decode(), 'image/png')['image_id']

    def corrupt(self, **fields):
        self.metadata.write_text(json.dumps({**self.original, **fields}), 'utf-8')

    def assert_corrupt(self):
        for action in (self.store.get_metadata, self.store.load, self.store.image_base64):
            with self.subTest(action=action.__name__), self.assertRaises(MCPImageError) as failure:
                action(self.id)
            self.assertEqual(failure.exception.code, 'IMAGE_CORRUPT')
        reply = MCPService(self.store).get_image_info(self.id)
        self.assertFalse(reply['ok'])
        self.assertEqual(reply['error']['code'], 'IMAGE_CORRUPT')

    def test_metadata_information_never_reports_tampered_bytes_as_healthy(self):
        raw = bytearray(self.raw); raw[-4] ^= 1
        self.image.write_bytes(raw)
        self.assert_corrupt()

    def test_invalid_metadata_mime_and_checksum_are_rejected(self):
        for field, value in [('mime_type', 'image/gif'), ('mime_type', 'image/jpeg'),
                             ('sha256', 'g' * 64), ('sha256', '0' * 64), ('image_id', str(uuid.uuid4()))]:
            with self.subTest(field=field, value=value):
                self.corrupt(**{field: value})
                self.assert_corrupt()

    def test_malformed_stored_sizes_fail_with_stable_error(self):
        for value in ('20', None, -1, True, 2.1, 0, len(self.raw) + 1):
            with self.subTest(size=value):
                self.corrupt(bytes=value)
                self.assert_corrupt()

    def test_expired_metadata_cannot_delete_another_images_bytes(self):
        other = self.upload()
        other_image, other_meta = self.store._paths(other)
        before = other_meta.read_bytes()
        self.corrupt(image_id=other, created_at=1)
        self.assertEqual(self.store.prune_older_than(3600), 0)
        self.assertTrue(self.image.exists())
        self.assertEqual(other_image.read_bytes(), self.raw)
        self.assertEqual(other_meta.read_bytes(), before)
        self.assertEqual(self.store.get_metadata(other)['sha256'], hashlib.sha256(self.raw).hexdigest())

    def test_valid_expired_record_removed(self):
        self.corrupt(created_at=1)
        self.assertEqual(self.store.prune_older_than(3600), 1)
        self.assertFalse(self.image.exists()); self.assertFalse(self.metadata.exists())

    def test_missing_record_and_damaged_record_differ(self):
        with self.assertRaises(MCPImageError) as failure:
            self.store.get_metadata(str(uuid.uuid4()))
        self.assertEqual(failure.exception.code, 'IMAGE_NOT_FOUND')
        self.metadata.write_text('{', 'utf-8')
        self.assert_corrupt()

    def test_large_pipeline_metadata_and_release(self):
        # Random RGB bytes produce a PNG larger than the base64 transport limit.
        import numpy as np
        buf = io.BytesIO()
        Image.fromarray(np.random.default_rng(18).integers(0, 256, (1500, 1500, 3), dtype=np.uint8)).save(buf, 'PNG')
        raw = buf.getvalue()
        self.assertGreater(len(raw), MAX_TRANSFER_BYTES)
        sha = hashlib.sha256(raw).hexdigest()
        rec = self.store.stage_pipeline(raw, 'image/png', sha)
        identifier = rec['image_id']
        self.assertEqual(self.store.get_metadata(identifier), rec)
        self.assertEqual(self.store.load(identifier).size, (1500, 1500))
        with self.assertRaises(MCPImageError) as failure:
            self.store.image_base64(identifier)
        self.assertEqual(failure.exception.code, 'IMAGE_TOO_LARGE')
        self.store.release_pipeline(identifier)
        self.assertFalse(self.store._paths(identifier)[0].exists())

    def test_non_object_metadata_rejected(self):
        self.metadata.write_text('[]', 'utf-8')
        self.assert_corrupt()
