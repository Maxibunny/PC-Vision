"""S06/S07: детерминированные эталоны для маски, метрик и частот."""
import unittest

import numpy as np
from PIL import Image

from vision.core.executor import execute
from vision.core.registry import InvalidParameters, REGISTRY, catalog, validate_parameters
from vision.methods import alpha_tools, frequency, image_analysis


class AnalysisTests(unittest.TestCase):
    def test_identity_preserves_alpha_and_pixels(self):
        rgba = Image.fromarray(np.array([[[10, 25, 30, 255], [100, 150, 170, 90]]], dtype=np.uint8), "RGBA")
        output = execute(rgba, "image_statistics")
        self.assertEqual(output.mode, "RGBA")
        np.testing.assert_array_equal(output, rgba)
        self.assertIsNot(output, rgba)

    def test_constant_gray_metrics_and_histograms(self):
        gray = Image.new("RGB", (16, 16), (128, 128, 128))
        data = image_analysis.analyze(gray)
        self.assertEqual(data["sampled_pixels"], 256)
        self.assertEqual(data["brightness_mean"], 128)
        self.assertEqual(data["contrast_std"], 0)
        self.assertEqual(data["sharpness_laplacian_variance"], 0)
        self.assertEqual(data["noise_mad_proxy"], 0)
        self.assertEqual(data["clipped_black_pct"], 0)
        self.assertEqual(data["clipped_white_pct"], 0)
        self.assertEqual(data["histogram_bin_width"], 4)
        for name in ("red", "green", "blue", "gray"):
            hist = data["histograms"][name]
            self.assertEqual(len(hist), 64)
            self.assertEqual(sum(hist), 256)
            self.assertEqual(hist[32], 256)
        self.assertEqual(data["dominant_colors"][0]["hex"], "#909090")
        self.assertEqual(data["dominant_colors"][0]["percent"], 100)

    def test_alpha_ignores_hidden_pixels(self):
        source = Image.fromarray(np.array([
            [[0, 0, 0, 255], [255, 255, 255, 0]],
            [[0, 0, 0, 255], [255, 255, 255, 127]]
        ], dtype=np.uint8), "RGBA")
        d = image_analysis.analyze(source)
        self.assertEqual(d["sampled_pixels"], 2)
        self.assertEqual(d["brightness_mean"], 0)
        self.assertEqual(d["clipped_black_pct"], 100)
        self.assertEqual(d["histograms"]["gray"][0], 2)

    def test_transparent_all_is_unsupported(self):
        with self.assertRaisesRegex(ValueError, "непрозрачных"):
            image_analysis.analyze(Image.new("RGBA", (4, 4), (255, 0, 0, 0)))

    def test_edge_detail_versus_constant(self):
        x = np.zeros((80, 80, 3), dtype=np.uint8)
        x[:, 40:] = 255
        data = image_analysis.analyze(Image.fromarray(x, "RGB"))
        self.assertGreater(data["contrast_std"], 100)
        self.assertGreater(data["sharpness_laplacian_variance"], 0)
        self.assertEqual(data["clipped_black_pct"], 50)
        self.assertEqual(data["clipped_white_pct"], 50)

    def test_shapes_and_catalog(self):
        result = catalog()
        self.assertEqual(result["count"], len(REGISTRY))
        self.assertGreaterEqual(len(REGISTRY), 79)
        self.assertEqual(REGISTRY["image_statistics"].result_type, "ANALYSIS")
        self.assertEqual(REGISTRY["fft_spectrum"].category, "Частотная обработка")


class FrequencyTests(unittest.TestCase):
    def setUp(self):
        self.gray_constant = Image.new("RGB", (64, 64), (90, 90, 90))
        xy = np.arange(64, dtype=np.float32)[None, :]
        signal = np.clip(np.rint(127 + 80 * np.cos(2 * np.pi * 8 * xy / 64)), 0, 255).astype(np.uint8)
        self.periodic = Image.fromarray(np.repeat(np.tile(signal, (64, 1))[:, :, None], 3, axis=2), "RGB")

    def test_lowpass_preserves_flat_color(self):
        for cutoff in (1.0, 15, 100):
            out = execute(self.gray_constant, "fft_low_pass", {"cutoff_percent": cutoff})
            self.assertEqual(out.getpixel((0, 0)), (90, 90, 90))
            self.assertEqual(out.getpixel((32, 32)), (90, 90, 90))

    def test_lowpass_reduces_periodic_contrast(self):
        out = frequency.low_pass(self.periodic, cutoff_percent=6)
        initial = np.asarray(self.periodic, dtype=np.float32)
        filtered = np.asarray(out, dtype=np.float32)
        self.assertLess(np.std(filtered), np.std(initial) * 0.3)

    def test_highpass_flat_is_neutral_gray(self):
        out = frequency.high_pass(self.gray_constant, cutoff_percent=15, gain=3)
        self.assertEqual(out.getpixel((1, 1)), (128, 128, 128))

    def test_highpass_detail_has_signed_deviations(self):
        out = frequency.high_pass(self.periodic, cutoff_percent=10, gain=1)
        array = np.asarray(out)[:, :, 0].astype(float)
        self.assertLess(array.min(), 100)
        self.assertGreater(array.max(), 150)
        self.assertLess(abs(array.mean() - 128), 1)

    def test_bandpass_constant_is_neutral_gray(self):
        result = execute(self.gray_constant, "fft_band_pass")
        self.assertEqual(result.getpixel((10, 10)), (128, 128, 128))

    def test_notch_reduces_selected_pair(self):
        out = execute(self.periodic, "fft_notch_reject", {
            "frequency_x": 25, "frequency_y": 0,
            "width_percent": 2, "strength": 1,
        })
        self.assertLess(np.std(np.asarray(out, dtype=np.float32)),
                        0.15 * np.std(np.asarray(self.periodic, dtype=np.float32)))
        self.assertAlmostEqual(float(np.mean(np.asarray(out))), 127, delta=1)

    def test_notch_zero_strength_is_identity(self):
        out = execute(self.periodic, "fft_notch_reject", {"strength": 0})
        np.testing.assert_array_equal(out, self.periodic)

    def test_spectrum_shape_dynamic_range(self):
        for window in (True, False):
            out = execute(self.periodic, "fft_spectrum", {"window": window})
            self.assertEqual(out.mode, "L")
            self.assertEqual(out.size, (64, 64))
            x = np.asarray(out)
            self.assertEqual(int(x[32, 32]), 0)
            self.assertGreater(x.max(), 0)

    def test_spectrum_flat_without_hann_black(self):
        out = frequency.spectrum(self.gray_constant, window=False)
        self.assertEqual(np.asarray(out).max(), 0)

    def test_spectrum_png_roundtrip_has_no_jpeg_artifacts(self):
        import base64
        import io
        from vision.core.image_io import as_data_uri
        out = execute(self.periodic, "fft_spectrum", {"window": False})
        data = as_data_uri(out, force_png=REGISTRY["fft_spectrum"].result_type == "SPECTRUM")
        self.assertTrue(data.startswith("data:image/png;base64,"))
        restored = Image.open(io.BytesIO(base64.b64decode(data.split(",", 1)[1])))
        np.testing.assert_array_equal(restored, out)

    def test_transparent_alpha_preserved(self):
        img = Image.fromarray(np.full((32, 32, 4), 150, dtype=np.uint8), "RGBA")
        for method in ("fft_low_pass", "fft_high_pass", "fft_band_pass", "fft_notch_reject"):
            out = execute(img, method)
            self.assertEqual(out.mode, "RGBA")
            self.assertTrue(np.array_equal(np.asarray(out)[..., 3], np.asarray(img)[..., 3]), method)

    def test_limits_and_invalid_parameters(self):
        with self.assertRaises(InvalidParameters):
            validate_parameters("fft_band_pass", {"low_percent": 60, "high_percent": 50})
        with self.assertRaises(InvalidParameters):
            validate_parameters("fft_notch_reject", {"frequency_x": 0, "frequency_y": 0})
        with self.assertRaises(InvalidParameters):
            execute(Image.new("RGB", (1001, 1000)), "fft_low_pass")


class AlphaRefinementTests(unittest.TestCase):
    def setUp(self):
        arr = np.zeros((9, 9, 4), dtype=np.uint8)
        arr[..., 0] = 200
        arr[2:7, 2:7, 3] = 255
        self.img = Image.fromarray(arr, "RGBA")

    def test_erode_and_dilate(self):
        small = execute(self.img, "alpha_refine", {"operation": "erode", "radius": 1})
        big = execute(self.img, "alpha_refine", {"operation": "dilate", "radius": 1})
        original = np.count_nonzero(np.asarray(self.img)[..., 3])
        self.assertLess(np.count_nonzero(np.asarray(small)[..., 3]), original)
        self.assertGreater(np.count_nonzero(np.asarray(big)[..., 3]), original)
        np.testing.assert_array_equal(np.asarray(small)[..., :3], np.asarray(self.img)[..., :3])

    def test_soft_edge_and_no_alpha(self):
        soft = execute(self.img, "alpha_refine", {"operation": "none", "radius": 0, "feather": 1})
        self.assertTrue(((np.asarray(soft)[..., 3] > 0) & (np.asarray(soft)[..., 3] < 255)).any())
        opaque = execute(Image.new("RGB", (9, 9), (1, 2, 3)), "alpha_refine")
        self.assertEqual(opaque.getpixel((0, 0)), (1, 2, 3, 255))

    def test_compositing_alpha_values(self):
        img = Image.fromarray(np.array([[[255, 0, 0, 0], [255, 0, 0, 255]]], dtype=np.uint8), "RGBA")
        result = execute(img, "alpha_composite", {"background": "white"})
        self.assertEqual(result.mode, "RGB")
        self.assertEqual(result.getpixel((0, 0)), (255, 255, 255))
        self.assertEqual(result.getpixel((1, 0)), (255, 0, 0))
        self.assertEqual(execute(img, "alpha_composite", {"background": "black"}).getpixel((0, 0)), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
