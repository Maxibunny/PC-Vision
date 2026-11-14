"""HTTP chain tests for Windows Django environment (skip only if Django missing)."""
import base64
import importlib.util
import io
import os
import unittest
from unittest.mock import AsyncMock, patch

from PIL import Image

DJANGO = importlib.util.find_spec('django') is not None
if DJANGO:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
    import django
    django.setup()
    from django.test import Client, SimpleTestCase
    from django.core import signing
    from django.core.files.uploadedfile import SimpleUploadedFile
else:
    Client = None
    SimpleTestCase = unittest.TestCase


@unittest.skipUnless(DJANGO, 'Django not installed in build container')
class WorkflowHttpTests(SimpleTestCase):
    def setUp(self):
        # The standalone unittest runner does not add Django's 'testserver' host.
        self.client = Client(HTTP_HOST='127.0.0.1')
        out = io.BytesIO()
        Image.new('RGB', (64, 48), 'blue').save(out, 'PNG')
        self.original = out.getvalue()
        out = io.BytesIO()
        Image.new('RGB', (64, 48), 'green').save(out, 'PNG')
        self.updated = out.getvalue()
        self.steps = [
            {'tool_name': 'cv_gaussian_filter', 'method_id':'gaussian_filter',
             'parameters': {'kernel_size':7, 'sigma': 1.5, 'strength': 1.0},
             'name_ru': 'Gaussian', 'category': 'Размытие и шум'},
            {'tool_name': 'cv_unsharp_mask', 'method_id':'unsharp_mask',
             'parameters': {}, 'name_ru': 'Резкость', 'category': 'Размытие и шум'},
        ]

    def image(self, raw=None):
        return SimpleUploadedFile('image.png', self.original if raw is None else raw,
                                  content_type='image/png')

    def plan(self):
        async def fake(*args, **kwargs):
            return {'steps': self.steps, 'task': 'Улучши', 'working_size':[64,48],
                    'downscaled':False, 'candidate_count': 4}
        with patch('vision.ai.workflow_views.plan_workflow', new_callable=AsyncMock) as impl:
            impl.side_effect = fake
            response = self.client.post('/api/ai/workflow/plan/',
                                        {'image': self.image(), 'prompt': 'Улучши'})
            # Confirm the async plan was actually awaited by the Django view.
            impl.assert_awaited_once()
        return response

    def fake_step(self, verdict='better'):
        async def outcome(payload, index, image):
            return {'result_id':'id', 'result_image':'data:image/png;base64,'+
                    base64.b64encode(self.updated).decode('ascii'),
                    'tool_name':self.steps[index]['tool_name'], 'method_id':self.steps[index]['method_id'],
                    'name_ru':self.steps[index]['name_ru'], 'category':'Размытие и шум',
                    'parameters': self.steps[index]['parameters'], 'assessment':{'verdict':verdict,
                    'reason':'мнение','source':'vlm_opinion'}, 'metrics':{'mse':10.0, 'psnr_db':34},
                    'step_index':index, 'total_steps':2, 'accepted':verdict!='worse',
                    'stopped': verdict == 'worse' or index == 1,
                    'stop_reason': 'MODEL_SUGGESTS_WORSE' if verdict == 'worse' else None}
        return outcome

    def test_planning_does_not_execute(self):
        with patch('vision.ai.workflow_views.run_workflow_step') as execute:
            response = self.plan()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['requires_confirmation'])
        self.assertEqual(response.json()['executed_tools'], [])
        execute.assert_not_called()

    def test_signed_plan_and_hash_bound_continuation(self):
        token = self.plan().json()['plan_token']
        with patch('vision.ai.workflow_views.run_workflow_step', self.fake_step()):
            initial = self.client.post('/api/ai/workflow/step/',
                                       {'image':self.image(), 'plan_token':token})
        self.assertEqual(initial.status_code, 200)
        body = initial.json()
        self.assertTrue(body['accepted'])
        self.assertEqual(body['next_step_index'], 1)
        self.assertTrue(body['requires_confirmation'])
        self.assertTrue(body['next_token'])
        with patch('vision.ai.workflow_views.run_workflow_step', self.fake_step()):
            wrong = self.client.post('/api/ai/workflow/step/',
                                     {'image':self.image(), 'plan_token':body['next_token']})
            correct = self.client.post('/api/ai/workflow/step/',
                                       {'image':self.image(self.updated), 'plan_token':body['next_token']})
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(wrong.json()['code'], 'IMAGE_CHANGED')
        self.assertEqual(correct.status_code, 200)
        self.assertIsNone(correct.json()['next_token'])
        self.assertTrue(correct.json()['stopped'])

    def test_changed_or_forged_image_is_rejected(self):
        token = self.plan().json()['plan_token']
        for value in [token+'broken', '', 'not_a_signature']:
            with self.subTest(token=value):
                response = self.client.post('/api/ai/workflow/step/',
                                            {'image':self.image(), 'plan_token':value})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()['code'], 'INVALID_PLAN')
        changed = self.client.post('/api/ai/workflow/step/',
                                   {'image':self.image(self.updated), 'plan_token':token})
        self.assertEqual(changed.status_code, 400)
        self.assertEqual(changed.json()['code'], 'IMAGE_CHANGED')

    def test_worse_prevents_next_token(self):
        token = self.plan().json()['plan_token']
        with patch('vision.ai.workflow_views.run_workflow_step', self.fake_step('worse')):
            result = self.client.post('/api/ai/workflow/step/',
                                      {'image':self.image(), 'plan_token':token})
        self.assertEqual(result.status_code, 200)
        self.assertFalse(result.json()['accepted'])
        self.assertIsNone(result.json()['next_token'])

    def test_b_is_not_silently_used(self):
        response = self.client.post('/api/ai/workflow/step/',
            {'image':self.image(), 'reference_image':self.image(),
             'plan_token':self.plan().json()['plan_token']})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'INVALID_PARAM')


if __name__ == '__main__':
    unittest.main()
