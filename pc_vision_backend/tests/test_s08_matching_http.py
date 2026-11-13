"""S08 HTTP contract. Execute with Django installed on the developer machine."""
import importlib.util
import io
import os
import unittest

import cv2
import numpy as np
from PIL import Image


@unittest.skipUnless(importlib.util.find_spec('django'), 'Django not installed in test environment')
class MatchingHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
        import django
        django.setup()
        from django.test import Client
        from django.core.files.uploadedfile import SimpleUploadedFile
        cls.client = Client(HTTP_HOST='127.0.0.1')
        cls.Upload = SimpleUploadedFile
        rng = np.random.default_rng(106)
        a = np.full((260, 280, 3), 225, dtype=np.uint8)
        for _ in range(110):
            x, y = map(int, rng.integers([20, 20], [260, 240]))
            cv2.circle(a, (x, y), int(rng.integers(3, 10)), (20, 40, 130), 2)
        b = cv2.warpAffine(a, np.float32([[1, 0, 10], [0, 1, 8]]), (280, 260))
        cls.first = Image.fromarray(a)
        cls.second = Image.fromarray(b)

    @staticmethod
    def png_bytes(image):
        stream = io.BytesIO()
        image.save(stream, format='PNG')
        return stream.getvalue()

    def send(self, method, second=None, **params):
        data = {'method': method, 'image': self.Upload('a.png', self.png_bytes(self.first), 'image/png')}
        if second is not None:
            data['reference_image'] = self.Upload('b.png', self.png_bytes(second), 'image/png')
        data.update(params)
        return self.client.post('/api/process-image/', data)

    def test_catalog_declares_required_second_image(self):
        r = self.client.get('/api/methods/')
        self.assertEqual(r.status_code, 200)
        methods = {m['method_id']: m for m in r.json()['methods']}
        self.assertEqual(methods['match_orb']['input_types'], ['IMAGE', 'REFERENCE_IMAGE'])

    def test_missing_second_upload_error(self):
        r = self.send('match_orb')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()['code'], 'MISSING_SECOND_IMAGE')

    def test_successful_two_image_request(self):
        r = self.send('match_orb', self.second)
        self.assertEqual(r.status_code, 200, r.content[:250])
        result = r.json()
        self.assertTrue(result['processed'].startswith('data:image/png;base64,'))
        self.assertEqual(result['feature_metrics']['kind'], 'matches')
        self.assertGreater(result['feature_metrics']['count'], 10)

    def test_unreliable_registration_returns_422(self):
        r = self.send('align_homography', Image.new('RGB', (280, 260), (255, 255, 255)))
        self.assertEqual(r.status_code, 422)
        self.assertEqual(r.json()['code'], 'REGISTRATION_FAILED')

    def test_invalid_parameters_are_rejected(self):
        r = self.send('match_orb', self.second, ratio='0.05')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()['code'], 'INVALID_PARAM')


if __name__ == '__main__':
    unittest.main()
