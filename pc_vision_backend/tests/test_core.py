"""Быстрые unit-тесты CV-core; не требуют запущенного Django или Android."""
import io
import unittest

import numpy as np
from PIL import Image

from vision.core.executor import UnknownMethod, execute
from vision.core.image_io import InvalidImage, read_image
from vision.core.registry import InvalidParameters, METHODS, REGISTRY, catalog, validate_parameters


class Uploaded:
    def __init__(self, data, mime):
        self._data = io.BytesIO(data)
        self.size = len(data)
        self.content_type = mime

    def read(self, n=-1):
        return self._data.read(n)


def png(image):
    result = io.BytesIO()
    image.save(result, "PNG")
    return result.getvalue()


class TestCore(unittest.TestCase):
    def setUp(self):
        self.image = Image.fromarray(np.array([[[20, 50, 100], [150, 90, 70]],
                                              [[40, 120, 200], [255, 200, 0]]], dtype=np.uint8))

    def test_no_missing_methods_and_keys(self):
        self.assertEqual(len(METHODS), len(REGISTRY))
        result = catalog()
        self.assertEqual(result["count"], len(METHODS))
        self.assertEqual({m["method_id"] for m in result["methods"]}, set(REGISTRY))

    def test_every_method_runs_and_produces_image(self):
        for method in METHODS:
            if "REFERENCE_IMAGE" in method.input_types or method.method_id in ("document_borders", "document_perspective", "document_scan", "ocr_extract_text"):
                # Paired, page-detection and external OCR methods require realistic fixtures / engine.
                continue
            with self.subTest(method=method.method_id):
                # GrabCut needs a meaningful interior rectangle and image dimensions.
                sample = self.image.resize((64, 64)) if method.method_id == "grabcut_foreground" else self.image
                output = execute(sample, method.method_id)
                self.assertIsInstance(output, Image.Image)
                self.assertGreater(output.width, 0)
                self.assertGreater(output.height, 0)

    def test_unknown_method_is_rejected(self):
        with self.assertRaises(UnknownMethod):
            execute(self.image, "shell_exec")

    def test_invalid_or_unknown_parameters_are_rejected(self):
        for params in ({"radius": -1}, {"radius": 500}, {"radius": "NaN"}, {"radius": "inf"}, {"radius": 2, "unexpected": 1}):
            with self.subTest(params=params), self.assertRaises(InvalidParameters):
                validate_parameters("blur", params)

    def test_blur_zero_is_identity(self):
        output = execute(self.image, "blur", {"radius": 0})
        np.testing.assert_array_equal(np.asarray(output), np.asarray(self.image))

    def test_grayscale_average_pixel(self):
        output = execute(self.image, "grayscale_average")
        self.assertEqual(output.getpixel((0, 0)), int((20 + 50 + 100) / 3))

    def test_grayscale_weighted_pixel(self):
        output = execute(self.image, "grayscale_weighted")
        self.assertEqual(output.getpixel((0, 0)), int(20 * .299 + 50 * .587 + 100 * .114))

    def test_luminance_pixel(self):
        output = execute(self.image, "grayscale_luminance")
        self.assertEqual(output.getpixel((0, 0)), int(20 * .2126 + 50 * .7152 + 100 * .0722))

    def test_grayscale_invert_pixel(self):
        output = execute(self.image, "grayscale_invert")
        self.assertEqual(output.getpixel((0, 0)), int(255 - (20 + 50 + 100) / 3))

    def test_flip_methods(self):
        hor = execute(self.image, "flip_horizontal")
        vert = execute(self.image, "flip_vertical")
        self.assertEqual(hor.getpixel((0, 0)), self.image.getpixel((1, 0)))
        self.assertEqual(vert.getpixel((0, 0)), self.image.getpixel((0, 1)))

    def test_rotations_preserve_pixels(self):
        for key in ["rotate_90", "rotate_180", "rotate_270"]:
            with self.subTest(key=key):
                output = execute(self.image, key)
                self.assertEqual(sorted(map(tuple, np.asarray(output).reshape(-1, 3))),
                                 sorted(map(tuple, np.asarray(self.image).reshape(-1, 3))))

    def test_custom_angle_zero(self):
        output = execute(self.image, "rotate_custom", {"angle": 0})
        np.testing.assert_array_equal(np.asarray(output), np.asarray(self.image))

    def test_resize_dimensions_and_limits(self):
        output = execute(self.image, "resize", {"width": 15, "height": 8})
        self.assertEqual(output.size, (15, 8))
        with self.assertRaises(InvalidParameters):
            execute(self.image, "resize", {"width": 0, "height": 8})
        with self.assertRaises(InvalidParameters):
            execute(self.image, "resize", {"width": 4096, "height": 4096})

    def test_gamma_lightens_and_rejects_bad_gamma(self):
        output = execute(self.image, "gamma_correction", {"gamma": .7})
        self.assertGreater(output.getpixel((0, 0))[0], 20)
        with self.assertRaises(InvalidParameters):
            execute(self.image, "gamma_correction", {"gamma": 0})

    def test_invalid_contrast_range(self):
        with self.assertRaises(InvalidParameters):
            execute(self.image, "linear_contrast", {
                "contrast_mode": "manual", "contrast_in_min": 200, "contrast_in_max": 100
            })

    def test_legacy_aliases(self):
        a = execute(self.image, "grayscale_weighted", {"gray_r_weight": .9,
                  "gray_g_weight": .05, "gray_b_weight": .05, "gray_normalize": True})
        self.assertGreater(a.getpixel((1, 0)), 100)
        b = execute(self.image, "gray_world", {"gray_world_strength": 0})
        np.testing.assert_array_equal(np.asarray(b), np.asarray(self.image))

    def test_color_pairs_valid(self):
        a = execute(self.image, "color_correction", {
            "color_pairs": "#143264>#FF0000", "strength": 1, "sigma": 10
        })
        self.assertNotEqual(a.getpixel((0, 0)), self.image.getpixel((0, 0)))

    def test_invalid_color_pairs(self):
        with self.assertRaises(InvalidParameters):
            execute(self.image, "color_correction", {"color_pairs": "garbage"})

    def test_image_read_png(self):
        x = read_image(Uploaded(png(self.image), "image/png"))
        np.testing.assert_array_equal(np.asarray(x), np.asarray(self.image))

    def test_image_reject_wrong_mime_and_broken_bytes(self):
        with self.assertRaises(InvalidImage):
            read_image(Uploaded(png(self.image), "image/jpeg"))
        with self.assertRaises(InvalidImage):
            read_image(Uploaded(b"not an image", "image/png"))

    def test_image_reject_large_file_metadata(self):
        obj = Uploaded(png(self.image), "image/png")
        obj.size = 13 * 1024 * 1024
        with self.assertRaises(InvalidImage):
            read_image(obj)

    def test_image_exif_orientation_applied(self):
        exif = Image.Exif()
        exif[274] = 6
        data = io.BytesIO()
        rectangular = Image.new("RGB", (3, 2), "red")
        rectangular.save(data, format="JPEG", exif=exif)
        output = read_image(Uploaded(data.getvalue(), "image/jpeg"))
        self.assertEqual(output.size, (2, 3))
        self.assertEqual(output.getexif().get(274), None)

    def test_original_not_mutated(self):
        initial = np.asarray(self.image).copy()
        execute(self.image, "gamma_correction")
        np.testing.assert_array_equal(np.asarray(self.image), initial)


if __name__ == "__main__":
    unittest.main()
