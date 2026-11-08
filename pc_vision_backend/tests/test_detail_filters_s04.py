"""S04 acceptance: contracts, noise suppression on synthetic references, limits."""
import unittest

import numpy as np
from PIL import Image, ImageFilter

from vision.core.executor import execute
from vision.core.registry import REGISTRY, InvalidParameters, catalog, validate_parameters

METHODS = ("gaussian_filter", "median_filter", "bilateral_filter", "unsharp_mask", "nlm_denoise")


def im(data):
    return Image.fromarray(np.asarray(data, dtype=np.uint8))


def mse(a, b):
    d = a.astype(np.float32) - b.astype(np.float32)
    return float(np.mean(d * d))


class S04DetailFilterTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(20261108)
        self.rng = rng
        base = np.full((64, 64, 3), 100, dtype=np.uint8)
        base[:, 32:] = (190, 140, 60)
        self.clean = base
        self.image = im(base)

    def test_methods_discoverable_preset_and_limits(self):
        self.assertTrue(set(METHODS).issubset(REGISTRY))
        self.assertGreaterEqual(len(REGISTRY), len(METHODS))
        self.assertEqual(catalog()["count"], len(REGISTRY))
        for key in METHODS:
            with self.subTest(method_id=key):
                spec = REGISTRY[key].as_dict()
                self.assertTrue(spec["use_cases"])
                self.assertTrue(spec["limitations"])
                self.assertTrue(spec["presets"])
                self.assertEqual(spec["category"], "Размытие и шум")
                for preset in spec["presets"]:
                    validate_parameters(key, preset["parameters"])
                result = execute(self.image, key)
                self.assertEqual(result.size, self.image.size)
                self.assertEqual(result.mode, "RGB")
                self.assertEqual(np.asarray(result).dtype, np.uint8)

    def test_grayscale_and_tiny(self):
        for shape in ((1, 1), (2, 3), (5, 5)):
            image = im(self.rng.integers(0, 255, shape, dtype=np.uint8))
            for key in METHODS:
                with self.subTest(size=shape, method=key):
                    result = execute(image, key)
                    self.assertEqual(result.mode, "L")
                    self.assertEqual(result.size, image.size)

    def test_identity_parameters(self):
        cases = {
            "gaussian_filter": {"strength": 0},
            "median_filter": {"strength": 0},
            "bilateral_filter": {"strength": 0},
            "unsharp_mask": {"amount_percent": 0},
            "nlm_denoise": {"strength": 0},
            "blur": {"radius": 0},
        }
        for key, params in cases.items():
            with self.subTest(method=key):
                result = execute(self.image, key, params)
                np.testing.assert_array_equal(np.asarray(result), self.clean)

    def test_constant_images_remain_constant(self):
        for key in METHODS:
            for color in ((130, 130, 130), (20, 90, 210)):
                with self.subTest(method=key, color=color):
                    image = Image.new("RGB", (48, 48), color)
                    out = np.asarray(execute(image, key))
                    self.assertLessEqual(int(np.max(np.abs(out[10:38, 10:38].astype(int) - np.asarray(color, dtype=int)))), 1)

    def test_preserve_alpha_all_methods_and_legacy_blur(self):
        data = self.rng.integers(0, 255, (16, 16, 4), dtype=np.uint8)
        data[:, :, 3] = np.arange(16, dtype=np.uint8)[None] * 17
        source = im(data)
        original = np.asarray(source).copy()
        for key in (*METHODS, "blur"):
            with self.subTest(method=key):
                result = execute(source, key)
                self.assertEqual(result.mode, "RGBA")
                np.testing.assert_array_equal(np.asarray(result)[:, :, 3], data[:, :, 3])
                np.testing.assert_array_equal(np.asarray(source), original)

    def test_gaussian_reduces_gaussian_noise_mse(self):
        clean = np.full((128, 128, 3), 128, dtype=np.uint8)
        noisy = np.clip(clean.astype(np.float32) + self.rng.normal(0, 20, clean.shape), 0, 255).astype(np.uint8)
        filtered = np.asarray(execute(im(noisy), "gaussian_filter", {"kernel_size": 5, "sigma": 1.1}))
        self.assertLess(mse(filtered, clean), mse(noisy, clean) * 0.4)

    def test_median_reduces_impulse_noise_mse(self):
        clean = np.full((90, 90, 3), 128, dtype=np.uint8)
        noisy = clean.copy()
        mask = self.rng.random((90, 90)) < 0.12
        noisy[mask] = np.where(self.rng.random(mask.sum())[:, None] < 0.5, 0, 255)
        filtered = np.asarray(execute(im(noisy), "median_filter", {"kernel_size": 3}))
        self.assertLess(mse(filtered, clean), mse(noisy, clean) * 0.06)

    def test_bilateral_preserves_step_edge_better_than_gaussian(self):
        clean = np.full((64, 64, 3), 40, dtype=np.uint8)
        clean[:, 32:] = 205
        noisy = np.clip(clean.astype(np.float32) + self.rng.normal(0, 12, clean.shape), 0, 255).astype(np.uint8)
        bilateral = np.asarray(execute(im(noisy), "bilateral_filter",
                                      {"diameter": 9, "sigma_color": 32, "sigma_space": 4}))
        gaussian = np.asarray(execute(im(noisy), "gaussian_filter",
                                     {"kernel_size": 9, "sigma": 2.0}))
        edge = lambda a: float(a[:, 32, :].mean() - a[:, 31, :].mean())
        self.assertGreater(edge(bilateral), edge(gaussian) + 70)
        self.assertLess(mse(bilateral[:, 8:24], clean[:, 8:24]), mse(noisy[:, 8:24], clean[:, 8:24]))

    def test_unsharp_reinforces_soft_step_without_excess_range(self):
        src = Image.new("L", (100, 32), 20)
        arr = np.asarray(src).copy()
        arr[:, 50:] = 235
        soft = im(arr).filter(ImageFilter.GaussianBlur(2.0))
        sharp = np.asarray(execute(soft, "unsharp_mask", {"radius": 2.0, "amount_percent": 150, "threshold": 0}))
        before = np.asarray(soft)
        self.assertGreater(int(sharp[:, 50].mean()) - int(sharp[:, 49].mean()),
                           int(before[:, 50].mean()) - int(before[:, 49].mean()))
        self.assertLessEqual(int(sharp.max()), 255)
        self.assertGreaterEqual(int(sharp.min()), 0)

    def test_nlm_reduces_fine_noise_in_flat_field(self):
        clean = np.full((64, 64, 3), 115, dtype=np.uint8)
        noisy = np.clip(clean.astype(np.float32) + self.rng.normal(0, 8, clean.shape), 0, 255).astype(np.uint8)
        out = np.asarray(execute(im(noisy), "nlm_denoise", {"h_luma": 12, "h_color": 12}))
        self.assertLess(mse(out[12:52, 12:52], clean[12:52, 12:52]),
                        mse(noisy[12:52, 12:52], clean[12:52, 12:52]))

    def test_invalid_kernel_and_ranges(self):
        invalid = (
            ("gaussian_filter", {"kernel_size": 4}),
            ("gaussian_filter", {"sigma": 0}),
            ("gaussian_filter", {"strength": 1.1}),
            ("median_filter", {"kernel_size": 4}),
            ("bilateral_filter", {"diameter": 6}),
            ("bilateral_filter", {"sigma_color": -1}),
            ("unsharp_mask", {"amount_percent": 400}),
            ("unsharp_mask", {"threshold": -1}),
            ("nlm_denoise", {"h_luma": "nan"}),
            ("nlm_denoise", {"h_color": 100}),
            ("nlm_denoise", {"extra": "foo"}),
        )
        for key, params in invalid:
            with self.subTest(method=key, values=params), self.assertRaises(InvalidParameters):
                execute(self.image, key, params)

    def test_large_nlm_is_rejected_before_processing(self):
        huge = Image.new("RGB", (1600, 1300), (20, 30, 40))
        with self.assertRaisesRegex(InvalidParameters, "2 млн"):
            execute(huge, "nlm_denoise")
        self.assertEqual(execute(huge, "nlm_denoise", {"strength": 0}).size, huge.size)

    def test_larger_rgb_smoke(self):
        big = im(self.rng.integers(15, 235, (768, 1024, 3), dtype=np.uint8))
        for key in METHODS[:-1]:
            with self.subTest(method=key):
                output = execute(big, key)
                self.assertEqual(output.size, big.size)
                self.assertEqual(output.mode, "RGB")


if __name__ == "__main__":
    unittest.main()
