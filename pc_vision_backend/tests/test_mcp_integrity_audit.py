"""Audit regression: no same-length tampering accepted by MCP storage."""
import base64
import io
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from pcvision_mcp.storage import MCPImageStore, MCPImageError


def sample_png() -> bytes:
    stream = io.BytesIO()
    Image.new('RGB', (20, 20), (20, 50, 140)).save(stream, 'PNG')
    return stream.getvalue()


class MCPIntegrityAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = MCPImageStore(Path(self.temp.name))
        self.raw = sample_png()
        self.id = self.store.ingest_base64(base64.b64encode(self.raw).decode(), 'image/png')['image_id']

    def test_unchanged_image_round_trip(self):
        self.assertEqual(self.store.load(self.id).size, (20, 20))
        payload = self.store.image_base64(self.id)
        self.assertEqual(base64.b64decode(payload['image_base64']), self.raw)

    def test_same_length_tampering_is_blocked_on_both_paths(self):
        path, _ = self.store._paths(self.id)
        raw = bytearray(path.read_bytes())
        raw[-4] ^= 1  # Same length, different SHA-256; no trust in PNG CRC alone.
        path.write_bytes(raw)
        for action in (lambda: self.store.load(self.id), lambda: self.store.image_base64(self.id)):
            with self.assertRaises(MCPImageError) as failure:
                action()
            self.assertEqual(failure.exception.code, 'IMAGE_CORRUPT')

    def test_indexed_png_transparency_survives_mcp_round_trip(self):
        paletted = Image.new('P', (12, 12), 0)
        paletted.putpalette([255, 0, 0, 0, 255, 0] + [0] * (256 * 3 - 6))
        paletted.info['transparency'] = 0
        paletted.putpixel((5, 5), 1)
        stream = io.BytesIO()
        paletted.save(stream, 'PNG')
        photo_id = self.store.ingest_base64(base64.b64encode(stream.getvalue()).decode(), 'image/png')['image_id']
        loaded = self.store.load(photo_id)
        self.assertEqual(loaded.mode, 'RGBA')
        self.assertEqual(loaded.getpixel((0, 0))[3], 0)
        self.assertEqual(loaded.getpixel((5, 5))[3], 255)

    def test_truncated_image_is_blocked(self):
        path, _ = self.store._paths(self.id)
        path.write_bytes(self.raw[:-5])
        with self.assertRaises(MCPImageError) as failure:
            self.store.load(self.id)
        self.assertEqual(failure.exception.code, 'IMAGE_CORRUPT')

    def test_corrupt_stored_metadata_is_blocked(self):
        import json
        path, metadata_path = self.store._paths(self.id)
        meta = json.loads(metadata_path.read_text('utf-8'))
        meta['sha256'] = '0' * 64
        metadata_path.write_text(json.dumps(meta), 'utf-8')
        with self.assertRaises(MCPImageError) as failure:
            self.store.load(self.id)
        self.assertEqual(failure.exception.code, 'IMAGE_CORRUPT')


if __name__ == '__main__':
    unittest.main()
