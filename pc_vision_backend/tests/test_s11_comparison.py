import unittest
import numpy as np
from PIL import Image

from vision.core.executor import execute
from vision.core.registry import REGISTRY, InvalidParameters, catalog
from vision.methods.comparison_s11 import compare_statistics, ComparisonNotPossible


def rgb(color, size=(64, 64)):
    return Image.new("RGB", size, color)


class S11ComparisonTests(unittest.TestCase):
    def test_catalog_and_inputs(self):
        for method in ("compare_quality", "difference_heatmap"):
            self.assertIn(method, REGISTRY)
            self.assertEqual(REGISTRY[method].input_types, ("IMAGE", "REFERENCE_IMAGE"))

    def test_identical_has_zero_error(self):
        stats = compare_statistics(rgb((17, 90, 240)), rgb((17, 90, 240)))
        self.assertEqual(stats["mse"], 0)
        self.assertEqual(stats["mae"], 0)
        self.assertIsNone(stats["psnr_db"])
        self.assertEqual(stats["ssim"], 1)
        self.assertTrue(stats["identical"])

    def test_exact_mse_and_psnr(self):
        a, b = rgb((0, 0, 0)), rgb((10, 10, 10))
        stats = compare_statistics(a, b)
        self.assertEqual(stats["mse"], 100)
        self.assertEqual(stats["mae"], 10)
        self.assertAlmostEqual(stats["psnr_db"], 28.1308, places=3)
        self.assertLess(stats["ssim"], 1)

    def test_mismatched_dimensions_fail_explicitly(self):
        with self.assertRaises(ComparisonNotPossible):
            compare_statistics(rgb((0, 0, 0)), rgb((0, 0, 0), (64, 65)))

    def test_comparison_does_not_mutate_inputs(self):
        a, b = rgb((10, 40, 90)), rgb((30, 20, 10))
        before = a.tobytes(), b.tobytes()
        image = execute(a, "compare_quality", {}, secondary_image=b)
        self.assertEqual((a.tobytes(), b.tobytes()), before)
        self.assertEqual(image.size, a.size)
        self.assertIn("pcvision_comparison", image.info)

    def test_heatmap_zero_is_black(self):
        a = rgb((90, 90, 90))
        result = execute(a, "difference_heatmap", {"threshold": 0}, secondary_image=a)
        self.assertEqual(result.getpixel((10, 10)), (0, 0, 0))

    def test_heatmap_changes_are_visible(self):
        a, b = rgb((100, 100, 100)), rgb((100, 100, 100))
        b.putpixel((20, 20), (250, 250, 250))
        heatmap = execute(a, "difference_heatmap", {"threshold": 10}, secondary_image=b)
        self.assertNotEqual(heatmap.getpixel((20, 20)), (0, 0, 0))
        self.assertEqual(heatmap.getpixel((19, 20)), (0, 0, 0))

    def test_threshold_and_view(self):
        a, b = rgb((10, 10, 10)), rgb((14, 14, 14))
        result = execute(a, "difference_heatmap", {"threshold": 5, "view": "gray"}, secondary_image=b)
        self.assertEqual(result.getpixel((0, 0)), (0, 0, 0))
        result = execute(a, "difference_heatmap", {"threshold": 3, "view": "gray"}, secondary_image=b)
        self.assertEqual(result.getpixel((0, 0)), (8, 8, 8))  # default intensity=2

    def test_alpha_white_background(self):
        a = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        b = rgb((255, 255, 255))
        self.assertEqual(compare_statistics(a, b)["mse"], 0)

    def test_bad_parameter_rejected(self):
        a = rgb((10, 10, 10))
        with self.assertRaises(InvalidParameters):
            execute(a, "difference_heatmap", {"intensity": 11}, secondary_image=a)

    def test_second_image_is_required(self):
        with self.assertRaises(InvalidParameters):
            execute(rgb((3, 3, 3)), "compare_quality")

    def test_ssim_under_noise(self):
        a = np.full((96, 96, 3), 128, dtype=np.uint8)
        rng = np.random.default_rng(8)
        noisy = np.clip(a.astype(int) + rng.integers(-20, 21, size=a.shape), 0, 255).astype(np.uint8)
        r = compare_statistics(Image.fromarray(a), Image.fromarray(noisy))
        self.assertGreater(r["mse"], 0)
        self.assertLess(r["ssim"], 1)

if __name__ == '__main__':
    unittest.main()
