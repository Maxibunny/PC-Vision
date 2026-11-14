"""S16 workflow safety, MCP routing and quality-feedback contracts."""
import asyncio
import base64
import io
import json
import unittest

from PIL import Image, ImageChops
from vision.ai.agent import AgentError
from vision.ai.workflow import (WORKFLOW_METHODS, assess_step, numerical_change,
    plan_workflow, verify_workflow_plan, run_workflow_step)


class FakeWire:
    def __init__(self, names=None):
        self.names = names or {'cv_gaussian_filter', 'cv_unsharp_mask', 'cv_auto_photo_fix'}
        self.calls = []
        buf = io.BytesIO()
        photo = Image.new('RGB', (64, 48), 'gray')
        photo.paste('white', (0, 0, 20, 48))
        photo.save(buf, format='PNG')
        self.output = base64.b64encode(buf.getvalue()).decode('ascii')

    async def list_tools(self):
        self.calls.append('list_tools')
        return [{'name': name, 'description': 'Test', 'input_schema': {'type': 'object'}}
                for name in sorted(self.names)]

    async def call_tool(self, name, arguments):
        self.calls.append(name)
        if name == 'ingest_image':
            return {'ok': True, 'image': {'image_id': '676642d3-7109-4a9c-974c-4db9176c85c4'}}
        if name == 'get_result_image':
            return {'ok': True, 'image': {'mime_type': 'image/png', 'image_base64': self.output}}
        return {'ok': True, 'result_id': '907c4ea6-9fa7-4393-b289-442242ce13a0'}


class FakeModel:
    def __init__(self, plan=None, verdict='better'):
        self.plan = plan or {'steps': [
            {'tool_name': 'cv_gaussian_filter', 'parameters': {'kernel_size': 5}},
            {'tool_name': 'cv_unsharp_mask', 'parameters': {}}]}
        self.verdict = verdict
        self.calls = []

    def chat(self, prompt, image, **kwargs):
        self.calls.append((prompt, kwargs))
        if 'second_image' in kwargs:
            return {'reply': json.dumps({'verdict': self.verdict, 'reason': 'Субъективная оценка'})}
        return {'reply': json.dumps(self.plan)}


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = Image.new('RGB', (64, 48), (55, 80, 125))

    def test_short_chain_uses_real_mcp_tools_list_only(self):
        wire = FakeWire()
        model = FakeModel()
        plan = asyncio.run(plan_workflow('Убери шум и повысить резкость', self.image, model=model, client=wire))
        self.assertEqual([x['tool_name'] for x in plan['steps']], ['cv_gaussian_filter', 'cv_unsharp_mask'])
        self.assertEqual(wire.calls, ['list_tools'])
        self.assertEqual(len(plan['steps']), 2)
        self.assertIn('sigma', plan['steps'][0]['parameters'])

    def test_hallucinated_method_denied(self):
        for name in ('cv_delete_files', 'cv_ocr_extract_text', 'cv_compare_quality'):
            reply = json.dumps({'steps': [{'tool_name': name}, {'tool_name': 'cv_unsharp_mask'}]})
            with self.subTest(name=name), self.assertRaises(AgentError):
                verify_workflow_plan(reply, ['gaussian_filter', 'unsharp_mask'])

    def test_too_many_too_few_repeated_denied(self):
        for names in [['cv_gaussian_filter'], ['cv_gaussian_filter'] * 2,
                      ['cv_gaussian_filter'] * 4]:
            with self.subTest(names=names), self.assertRaises(AgentError):
                verify_workflow_plan(json.dumps({'steps': [{'tool_name': x} for x in names]}),
                                     ['gaussian_filter'])

    def test_invalid_params_and_second_image_reference_denied(self):
        for key, val in [('kernel_size', 4), ('path', 'C:\\users'), ('image_id', 'fake')]:
            steps = [{'tool_name': 'cv_gaussian_filter', 'parameters': {key: val}},
                     {'tool_name': 'cv_unsharp_mask', 'parameters': {}}]
            with self.subTest(key=key), self.assertRaises(AgentError):
                verify_workflow_plan(json.dumps({'steps': steps}), ['gaussian_filter', 'unsharp_mask'])

    def test_bad_json_nan_and_unknown_verdict(self):
        with self.assertRaises(AgentError):
            verify_workflow_plan('{"steps": NaN}', ['gaussian_filter'])
        class BadModel:
            def chat(self, *args, **kwargs):
                return {'reply': '{"verdict":"perfect","reason":""}'}
        result = assess_step(self.image, self.image, 'Задача', 'Фильтр', model=BadModel())
        self.assertEqual(result['verdict'], 'uncertain')
        self.assertEqual(result['source'], 'unavailable')

    def test_mcp_step_and_vlm_good(self):
        wire = FakeWire()
        model = FakeModel(verdict='better')
        approved = verify_workflow_plan(json.dumps(model.plan), ['gaussian_filter', 'unsharp_mask'])
        value = asyncio.run(run_workflow_step({'steps':approved, 'task':'Сделай резче'}, 0,
                                            self.image, model=model, client=wire))
        self.assertTrue(value['accepted'])
        self.assertFalse(value['stopped'])
        self.assertEqual(value['assessment']['source'], 'vlm_opinion')
        self.assertTrue(value['metrics']['comparison_possible'])
        self.assertEqual(wire.calls, ['ingest_image', 'cv_gaussian_filter', 'get_result_image'])
        self.assertTrue(value['result_image'].startswith('data:image/png;base64,'))

    def test_worse_suggests_stop_without_blind_apply(self):
        wire = FakeWire()
        model = FakeModel(verdict='worse')
        approved = verify_workflow_plan(json.dumps(model.plan), ['gaussian_filter', 'unsharp_mask'])
        value = asyncio.run(run_workflow_step({'steps':approved, 'task':'Улучши'}, 0,
                                            self.image, model=model, client=wire))
        self.assertFalse(value['accepted'])
        self.assertTrue(value['stopped'])
        self.assertEqual(value['stop_reason'], 'MODEL_SUGGESTS_WORSE')

    def test_second_step_finishes(self):
        wire = FakeWire()
        model = FakeModel()
        approved = verify_workflow_plan(json.dumps(model.plan), ['gaussian_filter', 'unsharp_mask'])
        value = asyncio.run(run_workflow_step({'steps':approved, 'task':'Улучши'}, 1,
                                            self.image, model=model, client=wire))
        self.assertTrue(value['stopped'])
        self.assertEqual(value['step_index'], 1)

    def test_step_index_and_mcp_method_injection_denied(self):
        approved = verify_workflow_plan(json.dumps(FakeModel().plan), ['gaussian_filter', 'unsharp_mask'])
        for idx in (-1, 2, True):
            with self.subTest(idx=idx), self.assertRaises(AgentError):
                asyncio.run(run_workflow_step({'steps':approved}, idx, self.image, model=FakeModel(), client=FakeWire()))
        approved[0]['tool_name'] = 'cv_fake'
        with self.assertRaises(AgentError):
            asyncio.run(run_workflow_step({'steps':approved}, 0, self.image, model=FakeModel(), client=FakeWire()))

    def test_mse_not_equivalent_to_visual_quality(self):
        metrics = numerical_change(self.image, self.image)
        self.assertEqual(metrics['mse'], 0)
        self.assertIsNone(metrics['psnr_db'])
        self.assertTrue(metrics['comparison_possible'])
        self.assertFalse(numerical_change(self.image, Image.new('RGB',(20,20)))['comparison_possible'])

    def test_reject_corrupt_or_oversized_image(self):
        wire = FakeWire()
        wire.output = 'not_base64!'
        approved = verify_workflow_plan(json.dumps(FakeModel().plan), ['gaussian_filter', 'unsharp_mask'])
        with self.assertRaises(AgentError):
            asyncio.run(run_workflow_step({'steps':approved, 'task':'Улучши'}, 0,
                                          self.image, model=FakeModel(), client=wire))


    def test_two_real_mcp_core_operations_in_sequence(self):
        from pathlib import Path
        import tempfile
        from pcvision_mcp.storage import MCPImageStore
        from pcvision_mcp.service import MCPService
        class RealWire:
            def __init__(self, service):
                self.service = service
                self.calls = []
            async def call_tool(self, name, arguments):
                self.calls.append(name)
                if name == 'ingest_image':
                    return self.service.ingest_image(**arguments)
                if name in {'cv_gaussian_filter', 'cv_unsharp_mask'}:
                    return self.service.apply_method(arguments['image_id'], name[3:],
                        {key: value for key, value in arguments.items() if key != 'image_id'})
                if name == 'get_result_image':
                    return self.service.get_result_image(arguments['image_id'])
                raise AssertionError(name)
        original = Image.new('RGB', (80, 64), 'black')
        original.paste('white', (32, 0, 80, 64))
        plan = verify_workflow_plan(json.dumps(FakeModel().plan), ['gaussian_filter', 'unsharp_mask'])
        with tempfile.TemporaryDirectory() as directory:
            wire = RealWire(MCPService(MCPImageStore(Path(directory))))
            first = asyncio.run(run_workflow_step({'steps':plan, 'task':'Сгладь и увеличь резкость'},
                0, original, model=FakeModel(), client=wire))
            raw = base64.b64decode(first['result_image'].split(',', 1)[1])
            with Image.open(io.BytesIO(raw)) as decoded:
                intermediate = decoded.copy()
            second = asyncio.run(run_workflow_step({'steps':plan, 'task':'Сгладь и увеличь резкость'},
                1, intermediate, model=FakeModel(), client=wire))
            self.assertTrue(first['accepted'] and second['accepted'])
            self.assertTrue(second['stopped'])
            self.assertEqual(wire.calls.count('cv_gaussian_filter'), 1)
            self.assertEqual(wire.calls.count('cv_unsharp_mask'), 1)
            self.assertIsNotNone(ImageChops.difference(original, intermediate).getbbox())

    def test_every_safe_method_exists_in_catalog(self):
        from vision.core.registry import REGISTRY
        self.assertTrue(all(x in REGISTRY and len(REGISTRY[x].input_types) == 1 for x in WORKFLOW_METHODS))


if __name__ == '__main__':
    unittest.main()
