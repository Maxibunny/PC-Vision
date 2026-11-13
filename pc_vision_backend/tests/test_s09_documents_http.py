"""S09 HTTP contract. Runs on the user machine with Django installed."""
import importlib.util
import io
import os
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image


@unittest.skipUnless(importlib.util.find_spec('django'), 'Django not installed in test environment')
class DocumentHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
        import django
        django.setup()
        from django.test import Client
        from django.core.files.uploadedfile import SimpleUploadedFile
        cls.client = Client(HTTP_HOST='127.0.0.1')
        cls.Upload = SimpleUploadedFile
        arr = np.full((300, 360, 3), (30, 40, 60), np.uint8)
        cv2.fillConvexPoly(arr, np.int32([[50, 30], [300, 42], [309, 255], [40, 262]]), (250, 250, 250))
        cls.page = Image.fromarray(arr)

    def request(self, method, image=None, **params):
        image = self.page if image is None else image
        stream = io.BytesIO()
        image.save(stream, 'PNG')
        data = {'image': self.Upload('paper.png', stream.getvalue(), 'image/png'),
                'method': method}
        data.update(params)
        return self.client.post('/api/process-image/', data)

    def test_catalog_exposes_s09(self):
        result = self.client.get('/api/methods/')
        self.assertEqual(result.status_code, 200)
        methods = {m['method_id']: m for m in result.json()['methods']}
        self.assertEqual(methods['document_scan']['output_types'], ['SCAN'])
        self.assertEqual(methods['ocr_extract_text']['output_types'], ['OCR'])

    def test_perspective_returns_document_corners(self):
        result = self.request('document_perspective')
        self.assertEqual(result.status_code, 200, result.content[:220])
        self.assertEqual(len(result.json()['document']['corners_percent']), 4)

    def test_scan_returns_lossless_png(self):
        response = self.request('document_scan')
        self.assertEqual(response.status_code, 200, response.content[:250])
        self.assertTrue(response.json()['processed'].startswith('data:image/png;base64,'))

    def test_blank_paper_error_has_code(self):
        response = self.request('document_scan', Image.new('RGB', (180, 180), 'gray'))
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['code'], 'DOCUMENT_NOT_FOUND')

    def test_invalid_odd_window(self):
        response = self.request('document_scan', threshold_block='14')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'INVALID_PARAM')

    def test_missing_ocr_dependency_clear_error(self):
        from vision.methods.ocr_s09 import OCRUnavailable
        with patch('vision.methods.ocr_s09._engine', side_effect=OCRUnavailable('missing')):
            response = self.request('ocr_extract_text')
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['code'], 'OCR_UNAVAILABLE')


if __name__ == '__main__':
    unittest.main()
