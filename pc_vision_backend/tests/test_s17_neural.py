"""S17 contract and algorithm tests with a deterministic ONNX-session test double.

These tests cannot replace 12_TEST_NEURAL_MODELS.cmd with actual downloaded weights.
"""
from __future__ import annotations

from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from unittest import mock
import hashlib
import os
import tempfile
import unittest

import numpy as np
from PIL import Image

from vision.neural import models, inference, installer


class FakeInput:
    name = 'image_tensor:0'
    shape = [1, 1, 224, 224]


class FakeOutput:
    def __init__(self, name):
        self.name = name


class FakeSession:
    def __init__(self, kind):
        self.kind = kind
        self.calls = []

    def get_inputs(self):
        return [FakeInput()]

    def get_outputs(self):
        if self.kind == 'ssd':
            # Mimic a quantized ONNX export whose graph output order does
            # not match Model Zoo's documented semantic order.
            return [FakeOutput(name) for name in (
                'detection_classes:0', 'detection_boxes:0',
                'num_detections:0', 'detection_scores:0')]
        return []

    def run(self, requested, inputs):
        data = inputs['image_tensor:0']
        self.calls.append(data)
        if self.kind == 'ssd':
            values = {
                'num_detections:0': np.array([3]),
                'detection_boxes:0': np.array([[[.1, .2, .7, .9], [.3, .3, .6, .7], [.0, .0, .2, .2]]]),
                'detection_scores:0': np.array([[.91, .64, .08]]),
                'detection_classes:0': np.array([[7, 3, 1]]),
            }
            # If the caller requests all outputs by position, simulate the
            # bug from S17 by using the graph order instead.
            order = requested if requested is not None else [x.name for x in self.get_outputs()]
            return [values[name] for name in order]
        if self.kind == 'u2netp':
            y, x = np.indices((320, 320))
            return [np.where((x - 160)**2 + (y - 160)**2 < 90**2, 2.0, -1.0)[None, None].astype('float32')]
        if self.kind == 'sr':
            # Real pinned model accepts ONLY fixed 224x224.
            if data.shape != (1, 1, 224, 224):
                raise AssertionError(f'ONNX SR input must be 224x224, got {data.shape}')
            return [np.repeat(np.repeat(data, 3, 2), 3, 3)]
        raise AssertionError(self.kind)


class TestS17Neural(unittest.TestCase):
    def setUp(self):
        self.image = Image.new('RGB', (80, 60), (140, 70, 30))
        self.fake = {key: FakeSession(key) for key in models.MODEL_SPECS}
        patcher = mock.patch.object(inference, '_session', side_effect=lambda key: self.fake[key])
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_four_operations_three_weights(self):
        self.assertEqual(len(models.OPERATIONS), 4)
        self.assertEqual(set(models.MODEL_SPECS), {'ssd', 'u2netp', 'sr'})
        self.assertEqual({v.type for v in models.OPERATIONS.values()}, {'AI_TRANSFORM', 'AI_ANALYSIS'})

    def test_defaults_validate(self):
        for method in models.OPERATIONS:
            self.assertIsInstance(inference.validate(method, None, self.image.size), dict)

    def test_unknown_method_blocked(self):
        with self.assertRaisesRegex(inference.NeuralError, 'не найден'):
            inference.execute(self.image, 'random_python_code')

    def test_unrecognised_parameter_blocked(self):
        with self.assertRaises(inference.NeuralError):
            inference.validate('ai_object_detection', {'shell': 'whoami'}, self.image.size)

    def test_wrong_input_format_blocked(self):
        with self.assertRaises(inference.NeuralError):
            inference.validate('ai_saliency_segmentation', {'threshold': []}, self.image.size)

    def test_nonfinite_float_blocked(self):
        for raw in ('nan', 'inf', float('-inf')):
            with self.subTest(raw=raw), self.assertRaises(inference.NeuralError):
                inference.validate('ai_background_removal', {'edge_softness': raw}, self.image.size)

    def test_bool_not_accepted_as_int(self):
        with self.assertRaises(inference.NeuralError):
            inference.validate('ai_object_detection', {'max_objects': True}, self.image.size)

    def test_not_integer_rejected(self):
        with self.assertRaises(inference.NeuralError):
            inference.validate('ai_object_detection', {'max_objects': 2.4}, self.image.size)

    def test_pixel_limits_checked_before_session(self):
        big = Image.new('RGB', (900, 900))
        with self.assertRaises(inference.NeuralError) as error:
            inference.execute(big, 'ai_super_resolution')
        self.assertEqual(error.exception.code, 'IMAGE_TOO_LARGE')
        self.assertEqual(self.fake['sr'].calls, [])

    def test_detection_saves_boxes_and_scores(self):
        out, meta = inference.execute(self.image, 'ai_object_detection')
        self.assertEqual(out.size, self.image.size)
        self.assertEqual(meta['object_count'], 2)
        self.assertEqual(meta['objects'][0]['class_id'], 7)
        self.assertEqual(meta['objects'][0]['box_xyxy'], [16, 6, 72, 42])
        self.assertEqual(self.fake['ssd'].calls[0].dtype, np.uint8)
        self.assertEqual(self.image.getpixel((16, 6)), (140, 70, 30))

    def test_detection_max_objects_and_threshold(self):
        _, meta = inference.execute(self.image, 'ai_object_detection', {'max_objects': 1, 'confidence': .7})
        self.assertEqual(meta['object_count'], 1)

    def test_ssd_outputs_requested_by_name_not_graph_position(self):
        session = self.fake['ssd']
        original = session.run
        requested_names = []

        def spy(names, input_map):
            requested_names.extend(names or [])
            return original(names, input_map)

        session.run = spy
        output, metadata = inference.execute(self.image, 'ai_object_detection')
        self.assertEqual(output.size, self.image.size)
        self.assertEqual(metadata['object_count'], 2)
        self.assertEqual(requested_names, [
            'num_detections:0', 'detection_boxes:0',
            'detection_scores:0', 'detection_classes:0',
        ])

    def test_ssd_padding_with_different_array_lengths_is_accepted(self):
        self.fake['ssd'].run = lambda *_: [
            np.array([1.0]),
            np.array([[[.1, .2, .7, .9], [0, 0, 0, 0], [0, 0, 0, 0]]]),
            np.array([[.88, .0, .0]]),
            np.array([[7.0]]),
        ]
        _, metadata = inference.execute(self.image, 'ai_object_detection')
        self.assertEqual(metadata['object_count'], 1)
        self.assertEqual(metadata['objects'][0]['class_id'], 7)

    def test_ssd_nan_count_is_rejected(self):
        self.fake['ssd'].run = lambda *_: [
            np.array([np.nan]), np.zeros((1, 1, 4)),
            np.ones((1, 1)), np.ones((1, 1)),
        ]
        with self.assertRaises(inference.NeuralError) as error:
            inference.execute(self.image, 'ai_object_detection')
        self.assertEqual(error.exception.code, 'MODEL_OUTPUT_INVALID')

    def test_ssd_missing_named_output_reports_names(self):
        self.fake['ssd'].get_outputs = lambda: [FakeOutput('unknown_output')]
        with self.assertRaises(inference.NeuralError) as error:
            inference.execute(self.image, 'ai_object_detection')
        self.assertIn('unknown_output', str(error.exception))
        self.assertEqual(error.exception.code, 'MODEL_OUTPUT_INVALID')

    def test_ssd_clipping_nan_class_does_not_raise(self):
        self.fake['ssd'].run = lambda *_: [
            np.array([2]),
            np.array([[[.1, .2, .7, .9], [.1, .2, .7, .9]]]),
            np.array([[.91, .64]]),
            np.array([[7, np.nan]]),
        ]
        _, metadata = inference.execute(self.image, 'ai_object_detection')
        self.assertEqual(metadata['object_count'], 1)

    def test_detection_invalid_outputs_fail_closed(self):
        self.fake['ssd'].run = lambda *args: [np.array([4]), np.zeros((1, 1, 4)),
                                                np.zeros((1, 1)), np.zeros((1, 1))]
        with self.assertRaises(inference.NeuralError):
            inference.execute(self.image, 'ai_object_detection')

    def test_u2net_mask_is_binary_and_original_unchanged(self):
        out, meta = inference.execute(self.image, 'ai_saliency_segmentation')
        self.assertEqual(out.mode, 'L')
        self.assertEqual(out.size, self.image.size)
        self.assertEqual(set(np.asarray(out).ravel().tolist()), {0, 255})
        self.assertGreater(meta['mask_coverage_percent'], 5)
        self.assertEqual(self.image.mode, 'RGB')
        self.assertEqual(self.fake['u2netp'].calls[0].shape, (1, 3, 320, 320))

    def test_background_outputs_rgba(self):
        out, meta = inference.execute(self.image, 'ai_background_removal', {'edge_softness': 0})
        self.assertEqual(out.mode, 'RGBA')
        self.assertEqual(out.getchannel('A').getextrema(), (0, 255))
        self.assertEqual(meta['alpha_max'], 255)

    def test_existing_alpha_is_multiplied_not_erased(self):
        source = Image.new('RGBA', (80, 60), (140, 70, 30, 112))
        out, _ = inference.execute(source, 'ai_background_removal', {'edge_softness': 0})
        self.assertLessEqual(out.getchannel('A').getextrema()[1], 112)
        self.assertEqual(source.getchannel('A').getextrema(), (112, 112))

    def test_upscale_x3_retains_alpha(self):
        source = Image.new('RGBA', (12, 9), (100, 60, 20, 130))
        out, meta = inference.execute(source, 'ai_super_resolution')
        self.assertEqual(out.size, (36, 27))
        self.assertEqual(out.getchannel('A').getextrema(), (130, 130))
        self.assertEqual(meta['scale'], 3)
        self.assertEqual(self.fake['sr'].calls[0].shape, (1, 1, 224, 224))

    def test_upscale_rgb_stays_rgb(self):
        out, _ = inference.execute(self.image, 'ai_super_resolution')
        self.assertEqual(out.mode, 'RGB')
        self.assertEqual(out.size, (240, 180))

    def test_superres_small_arbitrary_dimensions_use_fixed_onnx_input(self):
        for size in ((1, 1), (12, 9), (96, 80), (175, 175)):
            with self.subTest(size=size):
                image = Image.new('RGB', size, (120, 80, 200))
                result, meta = inference.execute(image, 'ai_super_resolution')
                self.assertEqual(result.size, (size[0] * 3, size[1] * 3))
                self.assertEqual(meta['model_tile_size'], 224)
                self.assertTrue(all(item.shape == (1, 1, 224, 224)
                                    for item in self.fake['sr'].calls))

    def test_superres_tiles_large_images_without_resizing_source(self):
        width, height = 365, 240
        source = np.fromfunction(lambda y, x: (3 * x + 7 * y) % 256,
                                 (height, width), dtype=int).astype(np.float32) / 255
        actual = inference._superresolution_luma(source, self.fake['sr'])
        expected = np.repeat(np.repeat(source, 3, axis=0), 3, axis=1)
        np.testing.assert_array_equal(actual, expected)
        self.assertEqual(len(self.fake['sr'].calls), 6)  # 3 columns × 2 rows
        self.assertTrue(all(item.shape == (1, 1, 224, 224)
                            for item in self.fake['sr'].calls))

    def test_superres_large_rgba_preserves_transparency(self):
        photo = Image.new('RGBA', (230, 187), (95, 125, 155, 78))
        result, _ = inference.execute(photo, 'ai_super_resolution')
        self.assertEqual(result.size, (690, 561))
        self.assertEqual(result.getchannel('A').getextrema(), (78, 78))
        self.assertEqual(photo.size, (230, 187))

    def test_superres_bad_tiling_output_fails_closed(self):
        self.fake['sr'].run = lambda *args: [np.zeros((1, 1, 225, 225), dtype=np.float32)]
        with self.assertRaises(inference.NeuralError) as error:
            inference.execute(self.image, 'ai_super_resolution')
        self.assertEqual(error.exception.code, 'MODEL_OUTPUT_INVALID')

    def test_superres_bad_shape_rejected(self):
        self.fake['sr'].run = lambda *args: [np.zeros((1, 1, 20, 20), dtype=np.float32)]
        with self.assertRaises(inference.NeuralError):
            inference.execute(self.image, 'ai_super_resolution')

    def test_no_model_means_fail_no_fallback(self):
        with mock.patch.object(inference, '_session', side_effect=inference.NeuralError('MODEL_NOT_INSTALLED', 'missing')):
            with self.assertRaises(inference.NeuralError) as error:
                inference.execute(self.image, 'ai_super_resolution')
            self.assertEqual(error.exception.code, 'MODEL_NOT_INSTALLED')

    def test_status_not_ready_without_weights_or_runtime(self):
        with mock.patch.object(models, 'file_is_verified', return_value=False):
            status = models.catalog()
            self.assertEqual(status['ready_count'], 0)
            self.assertTrue(all(not op['ready'] for op in status['operations']))

    def test_status_model_metadata_and_licenses_present(self):
        for op in models.catalog()['operations']:
            self.assertIn(op['type'], ('AI_TRANSFORM', 'AI_ANALYSIS'))
            self.assertTrue(op['model_source'].startswith('https://'))
            self.assertEqual(op['license'], 'Apache-2.0')
            self.assertTrue(op['limitations'])
            self.assertTrue(op['hardware'])

    def test_model_path_sha_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.dict(os.environ, {'PCVISION_NEURAL_MODEL_DIR': directory}):
                spec = models.MODEL_SPECS['sr']
                (Path(directory) / spec.filename).write_bytes(b'not a model' * 1000)
                self.assertFalse(models.file_is_verified(spec))

    def test_installer_rejects_mismatched_download_and_cleans_temp(self):
        class Response(BytesIO):
            pass
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.dict(os.environ, {'PCVISION_NEURAL_MODEL_DIR': directory}):
                with mock.patch.object(installer, 'urlopen', return_value=Response(b'tampered' * 1000)):
                    with self.assertRaises(installer.DownloadError):
                        installer.install('sr')
                self.assertFalse(list(Path(directory).glob('*.part')))
                self.assertFalse((Path(directory) / 'super-resolution-10.onnx').exists())

    def test_installer_success_checksum_and_no_repeat(self):
        raw = b'modelbytes' * 300
        original = models.MODEL_SPECS['sr']
        altered = models.ModelSpec(**{**original.__dict__, 'sha256': hashlib.sha256(raw).hexdigest()})
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.dict(os.environ, {'PCVISION_NEURAL_MODEL_DIR': directory}):
                with mock.patch.dict(models.MODEL_SPECS, {'sr': altered}):
                    with mock.patch.object(installer, 'urlopen', return_value=BytesIO(raw)) as get:
                        location = installer.install('sr')
                        self.assertEqual(location.read_bytes(), raw)
                        self.assertEqual(installer.install('sr'), location)
                        get.assert_called_once()

    def test_mcp_service_reports_missing_model(self):
        from pcvision_mcp.service import MCPService
        with tempfile.TemporaryDirectory() as directory:
            from pcvision_mcp.storage import MCPImageStore
            store = MCPImageStore(base=Path(directory))
            buf = BytesIO()
            self.image.save(buf, format='PNG')
            import base64
            image = store.ingest_base64(base64.b64encode(buf.getvalue()).decode(), 'image/png')
            with mock.patch('pcvision_mcp.service.neural_execute', side_effect=inference.NeuralError('MODEL_NOT_INSTALLED','missing')):
                response = MCPService(store).apply_neural(image['image_id'], 'ai_super_resolution')
                self.assertFalse(response['ok'])
                self.assertEqual(response['error']['code'], 'MODEL_NOT_INSTALLED')


if __name__ == '__main__':
    unittest.main()
