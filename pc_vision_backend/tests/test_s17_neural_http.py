"""Optional Django HTTP integration for S17, skipped if Django is absent."""
import os
import unittest
from unittest import mock

try:
    import django
except ImportError:
    django = None

if django:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
    django.setup()
    from django.test import Client, SimpleTestCase
    from django.core.files.uploadedfile import SimpleUploadedFile
    from io import BytesIO
    from PIL import Image
    from vision.neural.inference import NeuralError


@unittest.skipUnless(django, 'Install Django to run S17 HTTP integration tests')
class S17HttpTests(unittest.TestCase):
    @staticmethod
    def _image():
        stream = BytesIO()
        Image.new('RGB', (32, 32), (45, 125, 205)).save(stream, format='PNG')
        return SimpleUploadedFile('sample.png', stream.getvalue(), content_type='image/png')

    def test_status_never_claims_uninstalled_model_ready(self):
        from django.test import Client
        with mock.patch('vision.neural.models.file_is_verified', return_value=False):
            data = Client(HTTP_HOST='127.0.0.1').get('/api/ai/neural/status/').json()
        self.assertEqual(len(data['operations']), 4)
        self.assertEqual(data['ready_count'], 0)

    def test_missing_file_fails_without_server_error(self):
        response = Client(HTTP_HOST='127.0.0.1').post('/api/ai/neural/process/', {'method_id': 'ai_background_removal'})
        self.assertEqual(response.status_code, 400)

    def test_invalid_parameter_rejected_before_model_call(self):
        response = Client(HTTP_HOST='127.0.0.1').post('/api/ai/neural/process/', {
            'method_id': 'ai_background_removal', 'image': self._image(),
            'parameters': '{"edge_softness": 100}'})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['code'], 'INVALID_PARAM')

    def test_missing_model_has_503(self):
        with mock.patch('vision.neural.inference._session', side_effect=NeuralError('MODEL_NOT_INSTALLED', 'missing')):
            response = Client(HTTP_HOST='127.0.0.1').post('/api/ai/neural/process/', {
                'method_id': 'ai_super_resolution', 'image': self._image()})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['code'], 'MODEL_NOT_INSTALLED')

    def test_valid_response_never_mislabels_generation(self):
        with mock.patch('vision.neural.views.execute', return_value=(Image.new('RGBA', (32, 32), (1,2,3,50)), {})):
            response = Client(HTTP_HOST='127.0.0.1').post('/api/ai/neural/process/', {
                'method_id': 'ai_background_removal', 'image': self._image()})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['generative_edit'], False)
        self.assertTrue(response.json()['processed'].startswith('data:image/png;base64,'))
