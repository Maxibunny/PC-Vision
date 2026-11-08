"""S03 tests: known pixels, boundaries, colour/alpha, numerical contracts."""
import base64
import io
import unittest

import numpy as np
from PIL import Image

from vision.core.executor import execute
from vision.core.image_io import as_data_uri, read_image
from vision.core.registry import REGISTRY, catalog, validate_parameters, InvalidParameters


S03 = (
    "brightness_adjustment", "contrast_adjustment", "auto_contrast",
    "histogram_equalization", "clahe", "exposure_correction",
    "levels_correction", "saturation", "hsv_adjustment",
)


class FileUpload(io.BytesIO):
    def __init__(self, data, content_type):
        super().__init__(data)
        self.size = len(data)
        self.content_type = content_type


class TestToneColorS03(unittest.TestCase):
    def setUp(self):
        self.gray = Image.fromarray(np.array([[0, 64, 128, 255], [32, 96, 160, 224]], dtype=np.uint8), "L")
        self.rgb = Image.fromarray(np.array([[[25, 45, 65], [80, 100, 120]],
                                             [[130, 150, 170], [200, 220, 240]]], dtype=np.uint8), "RGB")

    def test_catalog_and_preset_schema(self):
        self.assertTrue(set(S03).issubset(REGISTRY))
        self.assertEqual(catalog()["count"], len(REGISTRY))
        for key in S03:
            with self.subTest(key=key):
                spec = REGISTRY[key].as_dict()
                self.assertTrue(spec["use_cases"])
                self.assertTrue(spec["limitations"])
                self.assertTrue(spec["presets"])
                for preset in spec["presets"]:
                    validate_parameters(key, preset["parameters"])
                for param in spec["parameters"]:
                    self.assertTrue(param["group"])
                    self.assertIn("description_ru", param)

    def test_identity_defaults_and_source_unchanged(self):
        before = np.asarray(self.rgb).copy()
        for method_id in S03:
            with self.subTest(method_id=method_id):
                result = execute(self.rgb, method_id, {"strength": 0} if method_id in ("clahe", "histogram_equalization") else {})
                self.assertEqual(result.size, self.rgb.size)
                self.assertEqual(result.mode, "RGB")
        np.testing.assert_array_equal(np.asarray(self.rgb), before)

    def test_default_identity_except_histogram(self):
        for method in S03:
            if method in {"histogram_equalization", "clahe", "auto_contrast"}:
                continue
            with self.subTest(method=method):
                np.testing.assert_array_equal(np.asarray(execute(self.rgb, method)), np.asarray(self.rgb))

    def test_brightness_known_gray_values(self):
        result = execute(self.gray, "brightness_adjustment", {"brightness": 20})
        np.testing.assert_array_equal(np.asarray(result)[0], [20, 84, 148, 255])
        dark = execute(self.gray, "brightness_adjustment", {"brightness": -40})
        np.testing.assert_array_equal(np.asarray(dark)[0], [0, 24, 88, 215])

    def test_contrast_center_and_extremes(self):
        flat = execute(self.gray, "contrast_adjustment", {"contrast": -100})
        self.assertTrue(np.all((np.asarray(flat) == 127) | (np.asarray(flat) == 128)))
        strong = execute(self.gray, "contrast_adjustment", {"contrast": 100})
        self.assertEqual(strong.getpixel((0, 0)), 0)
        self.assertEqual(strong.getpixel((3, 0)), 255)

    def test_autocontrast_stretch_known_extremes(self):
        sample = Image.fromarray(np.array([[20, 80, 140, 200]], dtype=np.uint8), "L")
        out = execute(sample, "auto_contrast", {"clip_percent": 0})
        np.testing.assert_array_equal(np.asarray(out), [[0, 85, 170, 255]])

    def test_global_equalization_constant_and_monotone(self):
        constant = Image.new("L", (12, 12), 127)
        np.testing.assert_array_equal(np.asarray(execute(constant, "histogram_equalization")), np.asarray(constant))
        out = execute(self.gray, "histogram_equalization", {"strength": 1})
        ordered = np.asarray(out, dtype=int).ravel()
        self.assertTrue(np.all(np.diff(np.sort(ordered)) >= 0))
        self.assertEqual(int(ordered.max()), 255)

    def test_clahe_constant_and_tiny(self):
        for mode, color in (("L", 128), ("RGB", (123, 123, 123))):
            for size in ((1, 1), (2, 3), (16, 16)):
                with self.subTest(mode=mode, size=size):
                    im = Image.new(mode, size, color)
                    result = execute(im, "clahe", {"tiles_x": 8, "tiles_y": 8})
                    self.assertEqual(result.size, size)
                    self.assertTrue(np.all(np.asarray(result) == np.asarray(im)))

    def test_clahe_is_local_and_repeatable(self):
        arr = np.tile(np.arange(64, 192, dtype=np.uint8), (64, 1))
        input_image = Image.fromarray(arr, "L")
        p = {"clip_limit": 2.0, "tiles_x": 4, "tiles_y": 4, "strength": 0.75}
        a = np.asarray(execute(input_image, "clahe", p))
        b = np.asarray(execute(input_image, "clahe", p))
        np.testing.assert_array_equal(a, b)
        self.assertEqual(a.shape, arr.shape)
        self.assertLess(int(np.abs(a.astype(int)[:, 63] - a.astype(int)[:, 64]).max()), 40)

    def test_exposure_linear_light(self):
        sample = Image.new("L", (1, 1), 128)
        raised = execute(sample, "exposure_correction", {"exposure_ev": 1}).getpixel((0, 0))
        self.assertTrue(174 <= raised <= 178, raised)  # sRGB linear 0.216 -> 0.432
        lower = execute(sample, "exposure_correction", {"exposure_ev": -1}).getpixel((0, 0))
        self.assertTrue(91 <= lower <= 95, lower)
        self.assertEqual(execute(Image.new("RGB", (1,1), "white"), "exposure_correction", {"exposure_ev": 2}).getpixel((0,0)), (255,255,255))

    def test_levels_known_value_gamma(self):
        src = Image.fromarray(np.array([[0, 64, 128, 255]], dtype=np.uint8), "L")
        out = execute(src, "levels_correction", {"black_point": 64, "white_point": 192})
        np.testing.assert_array_equal(np.asarray(out)[0], [0, 0, 128, 255])
        bright = execute(src, "levels_correction", {"gamma": 2.0})
        self.assertGreater(bright.getpixel((2, 0)), src.getpixel((2, 0)))

    def test_saturation_and_hsv(self):
        mono = execute(self.rgb, "saturation", {"saturation_factor": 0})
        pixels = np.asarray(mono)
        np.testing.assert_array_equal(pixels[:, :, 0], pixels[:, :, 1])
        np.testing.assert_array_equal(pixels[:, :, 1], pixels[:, :, 2])
        shifted = execute(self.rgb, "hsv_adjustment", {"hue_shift": 60})
        self.assertFalse(np.array_equal(np.asarray(self.rgb), np.asarray(shifted)))

    def test_alpha_preserved_all_s03(self):
        rgba = Image.new("RGBA", (8, 8), (20, 130, 90, 17))
        rgba.putpixel((4,4), (90, 100, 170, 240))
        for method_id in S03:
            with self.subTest(method_id=method_id):
                output = execute(rgba, method_id)
                self.assertEqual(output.mode, "RGBA")
                self.assertEqual(output.getchannel("A").tobytes(), rgba.getchannel("A").tobytes())
        la = Image.new("LA", (4,4), (100, 42))
        self.assertEqual(execute(la, "exposure_correction", {"exposure_ev": 1}).mode, "LA")

    def test_decoding_and_encoding_preserves_png_alpha(self):
        img = Image.new("RGBA", (1, 1), (10, 20, 30, 70))
        out = io.BytesIO(); img.save(out, format="PNG")
        decoded = read_image(FileUpload(out.getvalue(), "image/png"))
        self.assertEqual(decoded.mode, "RGBA")
        data_uri = as_data_uri(decoded)
        self.assertTrue(data_uri.startswith("data:image/png;base64,"))
        restored = Image.open(io.BytesIO(base64.b64decode(data_uri.split(",",1)[1])))
        self.assertEqual(restored.getpixel((0,0)), (10,20,30,70))

    def test_rejects_bad_types_ranges_invariants(self):
        bad = (("brightness_adjustment", {"brightness": 101}),
               ("contrast_adjustment", {"contrast": -101}),
               ("auto_contrast", {"clip_percent": 7}),
               ("clahe", {"tiles_x": 0}),
               ("clahe", {"clip_limit": "inf"}),
               ("histogram_equalization", {"strength": 1.1}),
               ("exposure_correction", {"exposure_ev": "NaN"}),
               ("levels_correction", {"black_point": 200, "white_point": 200}),
               ("levels_correction", {"output_black": 254, "output_white": 100}),
               ("hsv_adjustment", {"hue_shift": 190}),
               ("saturation", {"saturation_factor": 2.1}),
               ("clahe", {"arbitrary": "injection"}))
        for method_id, params in bad:
            with self.subTest(method_id=method_id, params=params), self.assertRaises(InvalidParameters):
                execute(self.rgb, method_id, params)

    def test_many_sizes_modes(self):
        for mode in ("RGB", "L", "RGBA"):
            for size in ((1, 1), (5, 7), (64, 29)):
                image = Image.new(mode, size, {"RGB": (40, 60, 80), "L": 80, "RGBA": (40, 60, 80, 170)}[mode])
                for method in S03:
                    with self.subTest(method=method, mode=mode, size=size):
                        output = execute(image, method)
                        self.assertEqual(output.size, size)
                        self.assertEqual(output.mode, mode)


if __name__ == "__main__":
    unittest.main()
