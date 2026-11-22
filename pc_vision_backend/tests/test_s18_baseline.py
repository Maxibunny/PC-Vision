"""Unit tests for S18 baseline without Django or network."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import s18_baseline


class S18BaselineTests(unittest.TestCase):
    def test_sha256(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'image.txt'
            path.write_bytes(b'abc')
            self.assertEqual(s18_baseline.sha256(path),
                'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')

    def test_missing_is_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(s18_baseline, 'TRACKED', {'missing': s18_baseline.ROOT / 'nonexistent_s18_test_file'}):
                result = s18_baseline.build_report()
            self.assertEqual(result['checks']['files_found'], 0)
            self.assertIsNone(result['artifacts']['missing']['sha256'])

    def test_json_report(self):
        result = s18_baseline.build_report()
        self.assertEqual(json.loads(json.dumps(result))['stage'], 'S18')
        self.assertEqual(result['kind'], 'static_baseline_not_runtime_verification')


if __name__ == '__main__':
    unittest.main()
