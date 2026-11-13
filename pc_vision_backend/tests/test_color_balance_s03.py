"""S03 color/white balance: invariants, known numerical behavior and bounds."""
import unittest

import numpy as np
from PIL import Image

from vision.core.executor import execute
from vision.core.registry import REGISTRY, InvalidParameters, catalog, validate_parameters
from vision.methods import color_balance


NEW = ('white_balance', 'auto_white_balance', 'rgb_balance', 'temperature_tint', 'vibrance')


class ColorBalanceS03Tests(unittest.TestCase):
    def setUp(self):
        self.rgb = Image.fromarray(np.array([
            [(140, 120, 105), (190, 170, 145), (40, 45, 50)],
            [(180, 155, 135), (70, 85, 90), (210, 200, 190)],
        ], dtype=np.uint8), 'RGB')

    def test_registry_and_presets_are_valid(self):
        self.assertEqual(catalog()['count'], len(REGISTRY))
        for method_id in NEW:
            with self.subTest(method_id=method_id):
                self.assertIn(method_id, REGISTRY)
                spec = REGISTRY[method_id].as_dict()
                self.assertTrue(spec['use_cases'])
                self.assertTrue(spec['limitations'])
                self.assertTrue(spec['presets'])
                self.assertTrue(spec['mcp_available'])
                self.assertEqual(spec['mcp_tool'], f'cv_{method_id}')
                for preset in spec['presets']:
                    validate_parameters(method_id, preset['parameters'])

    def test_defaults_and_zero_strength_do_not_modify_source(self):
        before = np.asarray(self.rgb).copy()
        for key in NEW:
            with self.subTest(key=key):
                result = execute(self.rgb, key)
                if key == 'auto_white_balance':
                    # Auto mode may deliberately correct default casts.
                    self.assertEqual(result.size, self.rgb.size)
                else:
                    np.testing.assert_array_equal(np.asarray(result), before)
        np.testing.assert_array_equal(np.asarray(self.rgb), before)
        for key, parameters in (
            ('white_balance', {'neutral_hex': '#A58B71', 'strength': 0}),
            ('auto_white_balance', {'strength': 0}),
            ('rgb_balance', {'red_gain': 1.8, 'strength': 0}),
            ('temperature_tint', {'temperature_k': 4000, 'strength': 0}),
        ):
            with self.subTest(key=key, params=parameters):
                np.testing.assert_array_equal(np.asarray(execute(self.rgb, key, parameters)), before)

    def test_white_balance_neutralizes_known_gray_card(self):
        cast = Image.new('RGB', (6, 5), (190, 155, 125))
        output = execute(cast, 'white_balance', {'neutral_hex': '#BE9B7D', 'max_gain': 4.0})
        r, g, b = output.getpixel((0, 0))
        self.assertLessEqual(max(r, g, b) - min(r, g, b), 2)
        self.assertEqual(cast.getpixel((0, 0)), (190, 155, 125))

    def test_white_balance_strength_monotonic_on_casted_card(self):
        image = Image.new('RGB', (3, 3), (150, 130, 100))
        neutral = {'neutral_hex': '#968264'}
        partial = execute(image, 'white_balance', {**neutral, 'strength': 0.5}).getpixel((0, 0))
        complete = execute(image, 'white_balance', {**neutral, 'strength': 1.0}).getpixel((0, 0))
        spread = lambda pix: max(pix) - min(pix)
        self.assertLess(spread(complete), spread(partial))
        self.assertLess(spread(partial), spread(image.getpixel((0, 0))))

    def test_neutral_gray_and_gray_modes_are_identity(self):
        for mode in ('L', 'LA', 'RGB', 'RGBA'):
            image = Image.new(mode, (8, 7), {
                'L': 100, 'LA': (100, 160), 'RGB': (100, 100, 100),
                'RGBA': (100, 100, 100, 160),
            }[mode])
            for key in NEW:
                with self.subTest(mode=mode, key=key):
                    output = execute(image, key)
                    self.assertEqual(output.size, image.size)
                    self.assertEqual(output.mode, image.mode)
                    self.assertEqual(output.getpixel((2, 3)), image.getpixel((2, 3)))

    def test_auto_white_balance_reduces_chroma_cast(self):
        image = Image.new('RGB', (40, 40), (150, 130, 115))
        result = execute(image, 'auto_white_balance', {'neutral_chroma': 0.4, 'strength': 1})
        pixel = result.getpixel((20, 20))
        self.assertLess(max(pixel) - min(pixel), 4)

    def test_auto_white_balance_avoids_saturated_color_cast(self):
        for rgb in ((240, 15, 20), (20, 220, 30), (20, 20, 240)):
            image = Image.new('RGB', (10, 10), rgb)
            output = execute(image, 'auto_white_balance')
            self.assertEqual(output.getpixel((0, 0)), rgb)

    def test_auto_white_balance_lacks_candidates(self):
        for rgb in ((0, 0, 0), (255, 255, 255), (5, 5, 5)):
            self.assertEqual(execute(Image.new('RGB', (10, 10), rgb),
                                     'auto_white_balance').getpixel((1, 1)), rgb)

    def test_manual_rgb_balance_respects_independent_channels(self):
        source = Image.new('RGB', (4, 4), (80, 80, 80))
        output = execute(source, 'rgb_balance', {'red_gain': 1.5, 'blue_gain': 0.8})
        r, g, b = output.getpixel((2, 2))
        self.assertGreater(r, g)
        self.assertLess(b, g)

    def test_temperature_daylight_warm_and_cool(self):
        white = Image.new('RGB', (4, 3), (190, 190, 190))
        warm = execute(white, 'temperature_tint', {'temperature_k': 4500}).getpixel((1, 1))
        cold = execute(white, 'temperature_tint', {'temperature_k': 9500}).getpixel((1, 1))
        self.assertGreater(warm[0] - warm[2], 4)
        self.assertLess(cold[0] - cold[2], -4)
        neutral = execute(white, 'temperature_tint', {'temperature_k': 6504}).getpixel((1, 1))
        self.assertEqual(neutral, (190, 190, 190))

    def test_temperature_tint_moves_green_channel(self):
        gray = Image.new('RGB', (4, 4), (150, 150, 150))
        magenta = execute(gray, 'temperature_tint', {'tint': -0.8}).getpixel((1, 1))
        green = execute(gray, 'temperature_tint', {'tint': 0.8}).getpixel((1, 1))
        self.assertGreater(green[1] - (green[0] + green[2]) / 2,
                           magenta[1] - (magenta[0] + magenta[2]) / 2)

    def test_vibrance_preserves_neutrals_and_strong_saturation(self):
        gray = Image.new('RGB', (3, 3), (90, 90, 90))
        self.assertEqual(execute(gray, 'vibrance', {'amount': 1}).getpixel((0, 0)), (90, 90, 90))
        vivid = Image.new('RGB', (3, 3), (255, 0, 0))
        self.assertEqual(execute(vivid, 'vibrance', {'amount': 1}).getpixel((0, 0)), (255, 0, 0))
        muted = Image.new('RGB', (3, 3), (130, 110, 100))
        more = execute(muted, 'vibrance', {'amount': 1}).getpixel((1, 1))
        self.assertGreater(max(more) - min(more), 30)

    def test_existing_gray_world_keeps_transparency(self):
        rgba = Image.new('RGBA', (4, 3), (190, 160, 130, 73))
        output = execute(rgba, 'gray_world', {'gray_world_strength': 1.0})
        self.assertEqual(output.mode, 'RGBA')
        self.assertEqual(output.getpixel((0, 0))[3], 73)
        self.assertEqual(rgba.getpixel((0, 0)), (190, 160, 130, 73))

    def test_alpha_preserved_exactly_and_source_unchanged(self):
        arr = np.array([[[80, 100, 120, 0], [140, 120, 100, 128], [90, 110, 100, 255]]], dtype=np.uint8)
        rgba = Image.fromarray(arr, 'RGBA')
        for key in NEW:
            with self.subTest(method=key):
                output = execute(rgba, key, {
                    'white_balance': {'neutral_hex': '#A07864'},
                    'auto_white_balance': {'neutral_chroma': 0.5},
                    'rgb_balance': {'red_gain': 1.3},
                    'temperature_tint': {'temperature_k': 5200},
                    'vibrance': {'amount': 0.4},
                }[key])
                np.testing.assert_array_equal(np.asarray(output)[:, :, 3], arr[:, :, 3])
                np.testing.assert_array_equal(np.asarray(rgba), arr)

    def test_no_nan_bad_color_or_cross_range(self):
        cases = (
            ('white_balance', {'neutral_hex': '808080'}),
            ('white_balance', {'neutral_hex': '#GGGGGG'}),
            ('white_balance', {'max_gain': 0.5}),
            ('rgb_balance', {'red_gain': 'nan'}),
            ('rgb_balance', {'blue_gain': 3}),
            ('temperature_tint', {'temperature_k': 2000}),
            ('temperature_tint', {'temperature_k': 11000}),
            ('temperature_tint', {'tint': 1.1}),
            ('auto_white_balance', {'min_luma': 200, 'max_luma': 200}),
            ('auto_white_balance', {'neutral_chroma': 1}),
            ('vibrance', {'amount': -1.01}),
            ('vibrance', {'amount': 'inf'}),
            ('white_balance', {'arbitrary_command': 'rm -rf /'}),
        )
        for method_id, values in cases:
            with self.subTest(method_id=method_id, values=values):
                with self.assertRaises(InvalidParameters):
                    execute(self.rgb, method_id, values)

    def test_large_frame_smoke(self):
        data = np.random.default_rng(777).integers(20, 220, (480, 640, 3), dtype=np.uint8)
        image = Image.fromarray(data, 'RGB')
        for key in NEW:
            with self.subTest(method=key):
                result = execute(image, key, {
                    'white_balance': {'neutral_hex': '#8C907A'},
                    'auto_white_balance': {},
                    'rgb_balance': {'red_gain': 1.2},
                    'temperature_tint': {'temperature_k': 7600},
                    'vibrance': {'amount': 0.5},
                }[key])
                self.assertEqual(result.size, image.size)
                self.assertEqual(result.mode, 'RGB')


if __name__ == '__main__':
    unittest.main()
