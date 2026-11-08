"""S02: геометрия, полутоновые режимы, границы и защита от OOM."""
import unittest

import numpy as np
from PIL import Image

from vision.core.executor import execute
from vision.core.registry import InvalidParameters, REGISTRY, catalog, validate_parameters


class TestGeometryS02(unittest.TestCase):
    def setUp(self):
        self.image = Image.fromarray(np.array([
            [[10, 20, 30], [40, 50, 60], [70, 80, 90], [100, 110, 120]],
            [[130, 140, 150], [160, 170, 180], [190, 200, 210], [220, 230, 240]],
        ], dtype=np.uint8), "RGB")

    def test_method_registry_includes_s02_methods(self):
        expected = {"crop", "center_crop", "fit_to_square", "pad_image", "scale", "translate",
                    "grayscale_lightness", "grayscale_red_channel", "grayscale_green_channel",
                    "grayscale_blue_channel", "grayscale_custom_weights"}
        self.assertTrue(expected.issubset(REGISTRY))
        self.assertEqual(catalog()["count"], len(REGISTRY))

    def test_crop_normalized_coordinates(self):
        out = execute(self.image, "crop", {"left": 25, "right": 75, "top": 0, "bottom": 100})
        self.assertEqual(out.size, (2, 2))
        self.assertEqual(out.getpixel((0, 0)), (40, 50, 60))
        self.assertEqual(out.getpixel((1, 1)), (190, 200, 210))

    def test_crop_rejects_inverted_ranges(self):
        for param in ({"left": 80, "right": 20}, {"top": 100, "bottom": 10}, {"left": 99, "right": 99}):
            with self.subTest(param=param), self.assertRaises(InvalidParameters):
                execute(self.image, "crop", param)

    def test_crop_stays_nonempty_on_1_pixel(self):
        tiny = Image.new("RGB", (1, 1), (3, 4, 5))
        self.assertEqual(execute(tiny, "crop", {"left": 20, "right": 40}).size, (1, 1))

    def test_center_crop_landscape_and_portrait(self):
        self.assertEqual(execute(self.image, "center_crop", {"aspect_ratio": 1}).size, (2, 2))
        tall = Image.new("RGB", (2, 6), (1, 2, 3))
        self.assertEqual(execute(tall, "center_crop", {"aspect_ratio": 1}).size, (2, 2))

    def test_fit_square_background_and_aspect_ratio(self):
        out = execute(self.image, "fit_to_square", {"size": 32, "background": "white"})
        self.assertEqual(out.size, (32, 32))
        self.assertEqual(out.getpixel((0, 0)), (255, 255, 255))
        self.assertEqual(out.getpixel((16, 16))[0] > 0, True)

    def test_padding_avoids_pixel_loss(self):
        out = execute(self.image, "pad_image", {"margin_percent": 50, "background": "gray"})
        self.assertEqual(out.size, (8, 4))
        self.assertEqual(out.getpixel((0, 0)), (128, 128, 128))
        self.assertEqual(out.getpixel((2, 1)), self.image.getpixel((0, 0)))

    def test_scale_changes_size_without_mutating_original(self):
        orig = np.asarray(self.image).copy()
        self.assertEqual(execute(self.image, "scale", {"factor": 2}).size, (8, 4))
        self.assertEqual(execute(self.image, "scale", {"factor": 0.5}).size, (2, 1))
        np.testing.assert_array_equal(np.asarray(self.image), orig)

    def test_translate_empty_space_filled_correctly(self):
        result = execute(self.image, "translate", {"dx_percent": 25, "dy_percent": 0, "background": "white"})
        self.assertEqual(result.size, self.image.size)
        self.assertEqual(result.getpixel((0, 0)), (255, 255, 255))
        self.assertEqual(result.getpixel((1, 0)), self.image.getpixel((0, 0)))

    def test_invalid_params_and_color_rejected(self):
        for key, params in (("scale", {"factor": "nan"}),
                            ("center_crop", {"aspect_ratio": 0}),
                            ("fit_to_square", {"background": "../../etc"}),
                            ("translate", {"dx_percent": 101})):
            with self.subTest(key=key), self.assertRaises(InvalidParameters):
                validate_parameters(key, params)

    def test_preflight_avoids_large_allocations(self):
        large = Image.new("RGB", (4000, 3000))
        for key, params in (("scale", {"factor": 2}), ("pad_image", {"margin_percent": 15}),
                            ("rotate_custom", {"angle": 45})):
            with self.subTest(key=key), self.assertRaises(InvalidParameters):
                execute(large, key, params)

    def test_rgb_channels_and_lightness(self):
        self.assertEqual(execute(self.image, "grayscale_red_channel").getpixel((0, 0)), 10)
        self.assertEqual(execute(self.image, "grayscale_green_channel").getpixel((0, 0)), 20)
        self.assertEqual(execute(self.image, "grayscale_blue_channel").getpixel((0, 0)), 30)
        self.assertEqual(execute(self.image, "grayscale_lightness").getpixel((0, 0)), 20)

    def test_custom_weights_single_channel(self):
        out = execute(self.image, "grayscale_custom_weights", {
            "r_weight": 0, "g_weight": 1, "b_weight": 0, "normalize": True
        })
        self.assertEqual(out.getpixel((1, 0)), 50)

    def test_custom_weights_rejects_zero_sum(self):
        with self.assertRaises(InvalidParameters):
            execute(self.image, "grayscale_custom_weights", {
                "r_weight": 0, "g_weight": 0, "b_weight": 0
            })

    def test_all_new_methods_work_with_one_pixel(self):
        image = Image.new("RGB", (1, 1), (123, 45, 67))
        new = {"crop", "center_crop", "fit_to_square", "pad_image", "scale", "translate",
               "grayscale_lightness", "grayscale_red_channel", "grayscale_green_channel",
               "grayscale_blue_channel", "grayscale_custom_weights"}
        for key in new:
            with self.subTest(key=key):
                output = execute(image, key)
                self.assertIsInstance(output, Image.Image)
                self.assertGreaterEqual(output.width, 1)
                self.assertGreaterEqual(output.height, 1)


if __name__ == "__main__":
    unittest.main()
