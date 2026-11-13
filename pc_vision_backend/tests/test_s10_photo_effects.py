"""S10 reproducible synthetic tests; no claims on untested real-world image quality."""
import io
import unittest

import cv2
import numpy as np
from PIL import Image

from vision.core.executor import execute
from vision.core.image_io import as_data_uri
from vision.core.registry import REGISTRY, InvalidParameters, catalog
from vision.methods import photo_effects_s10 as impl

S10_METHODS = (
    'auto_photo_fix', 'night_photo_fix', 'landscape_photo_fix',
    'shadow_recovery', 'highlight_recovery', 'clarity_filter',
    'sepia_effect', 'posterize_effect', 'pencil_sketch', 'cartoon_effect',
    'vignette_effect', 'apply_colormap', 'microscope_contrast', 'particle_analysis',
)


class S10Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        yy, xx = np.mgrid[:80, :120]
        cls.pixels = np.stack(((xx * 2) % 256 + np.zeros_like(yy),
                               (yy * 3) % 256 + np.zeros_like(xx),
                               (xx + yy) % 256), axis=-1).astype(np.uint8)
        cls.image = Image.fromarray(cls.pixels)
        cls.rgba = cls.image.convert('RGBA')
        alpha = np.full((80, 120), 220, np.uint8)
        alpha[:20, :40] = 0
        alpha[40:65, 30:90] = 110
        cls.rgba.putalpha(Image.fromarray(alpha))
        cls.alpha = alpha

    def test_catalog_all_methods_and_categories(self):
        self.assertGreaterEqual(len(REGISTRY), 115)
        for key in S10_METHODS:
            with self.subTest(key=key):
                self.assertIn(key, REGISTRY)
                self.assertTrue(REGISTRY[key].category)
                self.assertFalse(REGISTRY[key].as_dict()['mcp_available'])
        self.assertEqual(catalog()['count'], len(REGISTRY))

    def test_all_preserve_alpha_size_and_input(self):
        original = np.array(self.rgba)
        for key in S10_METHODS:
            with self.subTest(key=key):
                result = execute(self.rgba, key)
                self.assertEqual(result.mode, 'RGBA')
                self.assertEqual(result.size, self.rgba.size)
                np.testing.assert_array_equal(np.asarray(result.getchannel('A')), self.alpha)
                np.testing.assert_array_equal(np.asarray(self.rgba), original)

    def test_all_rgb_modes_even_small_image(self):
        tiny = Image.fromarray(np.array([[[23, 34, 45], [125, 140, 150]],
                                             [[200, 190, 170], [3, 5, 10]]], np.uint8))
        for key in S10_METHODS:
            with self.subTest(key=key):
                result = execute(tiny, key)
                self.assertEqual(result.size, (2, 2))
                self.assertEqual(result.mode, 'RGB')

    def test_zero_strength_identity_effects(self):
        for key, params in (
            ('auto_photo_fix', dict(strength=0, noise_suppression=0, color_balance=0, sharpening=0)),
            ('night_photo_fix', dict(strength=0, noise_suppression=0, sharpening=0)),
            ('landscape_photo_fix', dict(strength=0, clarity=0, saturation=0)),
            ('shadow_recovery', dict(strength=0)),
            ('highlight_recovery', dict(strength=0)),
            ('clarity_filter', dict(strength=0)),
            ('sepia_effect', dict(strength=0)),
            ('posterize_effect', dict(strength=0)),
            ('pencil_sketch', dict(strength=0)),
            ('cartoon_effect', dict(strength=0)),
            ('vignette_effect', dict(strength=0)),
            ('apply_colormap', dict(strength=0)),
            ('microscope_contrast', dict(strength=0, denoise=0)),
        ):
            with self.subTest(key=key):
                result = execute(self.image, key, params)
                np.testing.assert_array_equal(np.asarray(result), self.pixels)

    def test_photo_pipeline_step_order_and_parameters(self):
        result = execute(self.image, 'auto_photo_fix')
        steps = result.info['pcvision_pipeline_steps']
        self.assertEqual([s['algorithm'] for s in steps],
            ['luminance_shadow_lift', 'luminance_highlight_compression', 'LAB_CLAHE',
             'bilateral_filter', 'HSV_saturation', 'Gaussian_unsharp'])
        self.assertTrue(all(s['name_ru'] and isinstance(s['parameters'], dict) for s in steps))
        self.assertEqual(len(execute(self.image, 'auto_photo_fix', dict(strength=0, sharpening=0, noise_suppression=0, color_balance=0)).info['pcvision_pipeline_steps']), 0)

    def test_night_pipeline_order(self):
        steps = execute(self.image, 'night_photo_fix').info['pcvision_pipeline_steps']
        self.assertEqual(steps[0]['algorithm'], 'bilateral_filter')
        self.assertEqual(steps[1]['algorithm'], 'luminance_shadow_lift')

    def test_landscape_pipeline_and_science_steps(self):
        self.assertEqual(len(execute(self.image, 'landscape_photo_fix').info['pcvision_pipeline_steps']), 4)
        steps = execute(self.image, 'microscope_contrast').info['pcvision_pipeline_steps']
        self.assertEqual([x['algorithm'] for x in steps], ['medianBlur', 'LAB_CLAHE'])
        self.assertEqual(execute(self.image, 'microscope_contrast', dict(strength=0, denoise=0)).info['pcvision_pipeline_steps'], [])

    def test_shadow_only_dark_region_adjusted(self):
        image = Image.fromarray(np.array([[[30, 30, 30], [240, 240, 240]]], np.uint8))
        result = np.asarray(execute(image, 'shadow_recovery', {'strength': 1}))
        self.assertGreater(result[0, 0, 0], 30)
        self.assertEqual(int(result[0, 1, 0]), 240)

    def test_highlight_only_light_region_adjusted(self):
        image = Image.fromarray(np.array([[[20, 20, 20], [240, 240, 240]]], np.uint8))
        result = np.asarray(execute(image, 'highlight_recovery', {'strength': 1}))
        self.assertEqual(int(result[0, 0, 0]), 20)
        self.assertLess(int(result[0, 1, 0]), 240)

    def test_sepia_tints_neutral_gray(self):
        gray = Image.new('RGB', (20, 20), (110, 110, 110))
        pixel = execute(gray, 'sepia_effect', {'strength': 1}).getpixel((0, 0))
        self.assertGreater(pixel[0], pixel[1])
        self.assertGreater(pixel[1], pixel[2])

    def test_posterize_exact_palette_levels(self):
        result = np.asarray(execute(self.image, 'posterize_effect', dict(levels=3, strength=1)))
        self.assertLessEqual(set(np.unique(result)), {0, 128, 255})

    def test_colormap_all_named_palettes_are_nontrivial(self):
        grayscale = Image.fromarray(np.tile(np.arange(0, 256, dtype=np.uint8), (5, 1)), 'L')
        for palette in impl.PALETTES:
            with self.subTest(palette=palette):
                out = impl.apply_colormap(grayscale, palette=palette)
                pixels = np.asarray(out)
                self.assertNotEqual(tuple(pixels[0, 0]), tuple(pixels[0, -1]))
                self.assertGreater(np.mean(np.abs(pixels.astype(np.int16))), 0)

    def test_colormap_min_max_validation(self):
        with self.assertRaises(InvalidParameters):
            execute(self.image, 'apply_colormap', dict(low=150, high=150))
        with self.assertRaises(InvalidParameters):
            execute(self.image, 'apply_colormap', dict(low=250, high=100))
        with self.assertRaises(InvalidParameters):
            execute(self.image, 'apply_colormap', dict(palette='false_thermal_measurement'))

    def test_particle_analysis_known_two_objects(self):
        canvas = np.zeros((100, 140, 3), np.uint8)
        cv2.rectangle(canvas, (10, 15), (19, 24), (240, 240, 240), -1)  # 100px
        cv2.rectangle(canvas, (50, 30), (69, 44), (240, 240, 240), -1)  # 300px
        result = execute(Image.fromarray(canvas), 'particle_analysis')
        m = result.info['pcvision_feature_metrics']
        self.assertEqual(m['count'], 2)
        self.assertEqual(m['drawn_count'], 2)
        self.assertIn('400', m['details'][0]['value'])
        self.assertIn('300', m['details'][1]['value'])
        short = execute(Image.fromarray(canvas), 'particle_analysis', dict(max_objects=1, min_area=150))
        self.assertEqual(short.info['pcvision_feature_metrics']['count'], 1)
        self.assertEqual(short.info['pcvision_feature_metrics']['drawn_count'], 1)

    def test_particle_analysis_ignores_fully_transparent_area(self):
        opaque = Image.new('RGBA', (60, 30), (200, 200, 200, 0))
        result = execute(opaque, 'particle_analysis')
        self.assertEqual(result.info['pcvision_feature_metrics']['count'], 0)

    def test_invalid_parameters_rejected(self):
        for key, params in (
            ('posterize_effect', dict(levels=1)),
            ('cartoon_effect', dict(edge_threshold=-1)),
            ('apply_colormap', dict(high=256)),
            ('shadow_recovery', dict(strength=1.1)),
            ('particle_analysis', dict(min_area=-1)),
            ('auto_photo_fix', dict(color_balance=float('nan'))),
            ('auto_photo_fix', dict(unexpected=1)),
        ):
            with self.subTest(key=key, params=params), self.assertRaises(InvalidParameters):
                execute(self.image, key, params)

    def test_output_as_data_uri_preserves_alpha(self):
        import base64
        out = execute(self.rgba, 'sepia_effect')
        encoded = as_data_uri(out)
        self.assertTrue(encoded.startswith('data:image/png;base64,'))
        decoded = Image.open(io.BytesIO(base64.b64decode(encoded.split(',', 1)[1])))
        np.testing.assert_array_equal(np.asarray(decoded.getchannel('A')), self.alpha)

    def test_deterministic(self):
        for key in ('auto_photo_fix', 'night_photo_fix', 'landscape_photo_fix',
                    'cartoon_effect', 'pencil_sketch', 'apply_colormap', 'particle_analysis'):
            with self.subTest(key=key):
                first = np.asarray(execute(self.image, key))
                second = np.asarray(execute(self.image, key))
                np.testing.assert_array_equal(first, second)

    def test_limit_large_complex_photo_pipeline(self):
        large = Image.new('RGB', (2001, 2000), (120, 120, 120))
        for key in ('auto_photo_fix', 'night_photo_fix', 'landscape_photo_fix',
                    'microscope_contrast', 'particle_analysis', 'pencil_sketch', 'cartoon_effect'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                execute(large, key)


if __name__ == '__main__':
    unittest.main()

class S10ApiMetadataContract(unittest.TestCase):
    def test_steps_are_json_serializable(self):
        import json
        image = Image.new('RGB', (30, 20), (30, 120, 170))
        for key in ('auto_photo_fix', 'night_photo_fix', 'landscape_photo_fix', 'microscope_contrast'):
            result = execute(image, key)
            serialized = json.dumps(result.info['pcvision_pipeline_steps'], ensure_ascii=False)
            self.assertTrue(serialized.startswith('['))

    def test_feature_metrics_are_json_serializable(self):
        import json
        image = Image.new('RGB', (30, 20), (150, 150, 150))
        result = execute(image, 'particle_analysis', {'min_area': 1})
        details = result.info['pcvision_feature_metrics']
        self.assertEqual(details['count'], 1)
        self.assertIn('Частицы', json.dumps(details, ensure_ascii=False))
