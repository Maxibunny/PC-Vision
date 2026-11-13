"""S04/S05 reference shapes and contract checks for task-specific algorithms."""
import base64
import io
import unittest

import numpy as np
from PIL import Image, ImageFilter

from vision.core.executor import execute
from vision.core.image_io import as_data_uri
from vision.core.registry import REGISTRY, catalog, InvalidParameters, validate_parameters

S04_EXTRA = ("box_blur", "high_boost_sharpen")
THRESHOLDS = ("global_threshold", "otsu_threshold", "adaptive_mean_threshold", "adaptive_gaussian_threshold")
MORPH = ("erosion", "dilation", "opening", "closing", "morph_gradient")
EDGES = ("sobel_edges", "laplacian_edges", "canny_edges")
CONTOURS = ("contour_boxes", "contour_hulls")
S05 = THRESHOLDS + MORPH + EDGES + CONTOURS
BINARY = THRESHOLDS + MORPH + ("canny_edges",)


def im(data):
    return Image.fromarray(np.asarray(data, dtype=np.uint8))


class TestThresholdMorphEdgesS05(unittest.TestCase):
    def setUp(self):
        self.source = im(np.tile(np.arange(0, 255, 4, dtype=np.uint8)[None, :], (64, 1)))

    def test_62_methods_catalog_and_contract(self):
        self.assertGreaterEqual(len(REGISTRY), 62)
        self.assertEqual(catalog()["count"], len(REGISTRY))
        for key in S04_EXTRA + S05:
            with self.subTest(key=key):
                method = REGISTRY[key]
                spec = method.as_dict()
                self.assertTrue(spec['use_cases'])
                self.assertTrue(spec['limitations'])
                self.assertTrue(spec['presets'])
                self.assertEqual(spec['category'],
                                 'Размытие и шум' if key in S04_EXTRA else
                                 'Порог' if key in THRESHOLDS else
                                 'Морфология' if key in MORPH else 'Границы и контуры')
                for preset in spec['presets']:
                    validate_parameters(key, preset['parameters'])
                self.assertEqual(spec['output_types'], [spec['output_types'][0]])

    def test_mask_modes_and_binary_values(self):
        for key in BINARY:
            with self.subTest(key=key):
                result = execute(self.source, key)
                self.assertEqual(result.mode, 'L')
                self.assertEqual(result.size, self.source.size)
                self.assertTrue(set(np.unique(result)).issubset({0, 255}))
                self.assertEqual(REGISTRY[key].result_type, 'MASK')

    def test_png_mask_roundtrip_is_lossless(self):
        mask = execute(self.source, 'global_threshold', {'threshold': 115})
        uri = as_data_uri(mask, force_png=True)
        self.assertTrue(uri.startswith('data:image/png;base64,'))
        decoded = Image.open(io.BytesIO(base64.b64decode(uri.split(',', 1)[1])))
        self.assertEqual(decoded.mode, 'L')
        np.testing.assert_array_equal(np.asarray(mask), np.asarray(decoded))

    def test_png_mask_avoids_jpeg_artifacts(self):
        pixels = np.indices((40, 40)).sum(axis=0) % 2 * 255
        mask = im(pixels)
        uri = as_data_uri(mask, force_png=True)
        decoded = Image.open(io.BytesIO(base64.b64decode(uri.split(',', 1)[1])))
        np.testing.assert_array_equal(np.asarray(decoded), pixels)

    def test_global_threshold_strict_greater_and_invert(self):
        values = im(np.array([[0, 100, 127, 128, 255]], dtype=np.uint8))
        out = execute(values, 'global_threshold', {'threshold': 127})
        self.assertEqual(np.asarray(out).tolist()[0], [0, 0, 0, 255, 255])
        inverted = execute(values, 'global_threshold', {'threshold': 127, 'invert': True})
        self.assertEqual(np.asarray(inverted).tolist()[0], [255, 255, 255, 0, 0])

    def test_threshold_rgb_luma_not_any_rgb_channel(self):
        colors = im([[[255, 0, 0], [0, 255, 0], [0, 0, 255]]])
        # OpenCV gray conversion: red 76, green 150, blue 29.
        out = execute(colors, 'global_threshold', {'threshold': 100})
        self.assertEqual(np.asarray(out).tolist()[0], [0, 255, 0])

    def test_otsu_bimodal(self):
        values = np.full((64, 96), 30, dtype=np.uint8)
        values[:, 48:] = 200
        out = np.asarray(execute(im(values), 'otsu_threshold'))
        self.assertEqual(out[:, :48].max(), 0)
        self.assertEqual(out[:, 48:].min(), 255)

    def test_otsu_inversion_and_blur(self):
        values = np.full((30, 30), 30, dtype=np.uint8)
        values[10:20, 10:20] = 220
        normal = np.asarray(execute(im(values), 'otsu_threshold', {'blur_size': 1}))
        inverse = np.asarray(execute(im(values), 'otsu_threshold', {'blur_size': 1, 'invert': True}))
        np.testing.assert_array_equal(normal + inverse, 255)
        self.assertEqual(int(normal[15, 15]), 255)
        self.assertEqual(int(normal[0, 0]), 0)

    def test_adaptive_local_variable_light_and_invert(self):
        x = np.linspace(60, 210, 120).astype(np.uint8)
        base = np.tile(x, (100, 1))
        base[45:55, :] = np.maximum(0, base[45:55, :].astype(np.int16) - 60).astype('uint8')
        for key in ('adaptive_mean_threshold', 'adaptive_gaussian_threshold'):
            with self.subTest(method=key):
                out = np.asarray(execute(im(base), key, {'block_size': 31, 'c_offset': 5, 'invert': True}))
                self.assertGreater(np.mean(out[47:53, 15:105] == 255), 0.85)
                self.assertLess(np.mean(out[15:25, 15:105] == 255), 0.15)

    def test_morphology_erodes_and_dilates_square(self):
        arr = np.zeros((25, 25), dtype=np.uint8)
        arr[8:17, 8:17] = 255
        img = im(arr)
        eroded = np.asarray(execute(img, 'erosion', {'kernel_shape': 'rect', 'kernel_size': 3}))
        dilated = np.asarray(execute(img, 'dilation', {'kernel_shape': 'rect', 'kernel_size': 3}))
        self.assertEqual(np.count_nonzero(eroded), 7 * 7)
        self.assertEqual(np.count_nonzero(dilated), 11 * 11)

    def test_opening_removes_isolated_pixel(self):
        arr = np.zeros((31, 31), dtype=np.uint8)
        arr[9:21, 9:21] = 255
        arr[3, 3] = 255
        out = np.asarray(execute(im(arr), 'opening', {'kernel_shape': 'rect', 'kernel_size': 3}))
        self.assertEqual(out[3, 3], 0)
        self.assertEqual(out[15, 15], 255)
        self.assertEqual(np.count_nonzero(out), 12 * 12)

    def test_closing_fills_hole(self):
        arr = np.zeros((31, 31), dtype=np.uint8)
        arr[6:25, 6:25] = 255
        arr[15, 15] = 0
        out = np.asarray(execute(im(arr), 'closing', {'kernel_shape': 'rect', 'kernel_size': 3}))
        self.assertEqual(out[15, 15], 255)
        self.assertEqual(out[0, 0], 0)

    def test_gradient_marks_only_boundary(self):
        arr = np.zeros((31, 31), dtype=np.uint8)
        arr[8:23, 8:23] = 255
        out = np.asarray(execute(im(arr), 'morph_gradient'))
        self.assertEqual(out[15, 15], 0)
        self.assertEqual(out[8, 15], 255)
        self.assertEqual(out[0, 0], 0)

    def test_morphology_inverse_foreground(self):
        arr = np.full((25, 25), 255, dtype=np.uint8)
        arr[9:16, 9:16] = 0
        out = np.asarray(execute(im(arr), 'erosion', {'invert': True, 'kernel_shape': 'rect'}))
        self.assertEqual(out[12, 12], 255)
        self.assertEqual(out[0, 0], 0)
        self.assertEqual(np.count_nonzero(out), 25)

    def test_cross_vs_rect_kernel_shape(self):
        arr = np.zeros((25, 25), dtype=np.uint8)
        arr[12, 12] = 255
        circle = np.asarray(execute(im(arr), 'dilation', {'kernel_shape': 'cross', 'kernel_size': 3}))
        square = np.asarray(execute(im(arr), 'dilation', {'kernel_shape': 'rect', 'kernel_size': 3}))
        self.assertEqual(np.count_nonzero(circle), 5)
        self.assertEqual(np.count_nonzero(square), 9)

    def test_sobel_laplacian_constant_no_spurious_edges(self):
        gray = Image.new('L', (64, 64), 110)
        for key in ('sobel_edges', 'laplacian_edges'):
            out = np.asarray(execute(gray, key))
            self.assertEqual(int(out.max()), 0)

    def test_sobel_detects_vertical_edge(self):
        arr = np.zeros((64, 64), dtype=np.uint8)
        arr[:, 32:] = 200
        out = np.asarray(execute(im(arr), 'sobel_edges'))
        self.assertEqual(out[20, 20], 0)
        self.assertGreater(out[20, 31], 100)
        self.assertGreater(out[20, 32], 100)

    def test_sobel_threshold_is_binary(self):
        arr = np.zeros((50, 50), dtype=np.uint8)
        arr[:, 25:] = 200
        out = np.asarray(execute(im(arr), 'sobel_edges', {'threshold': 80}))
        self.assertTrue(set(np.unique(out)).issubset({0, 255}))

    def test_laplacian_detects_edge(self):
        arr = np.zeros((50, 50), dtype=np.uint8)
        arr[:, 25:] = 200
        out = np.asarray(execute(im(arr), 'laplacian_edges'))
        self.assertEqual(out[20, 20], 0)
        self.assertGreater(out[20, 24], 20)

    def test_canny_two_edges_and_tuning(self):
        arr = np.zeros((60, 60), dtype=np.uint8)
        arr[15:45, 15:45] = 255
        out = np.asarray(execute(im(arr), 'canny_edges', {'low_threshold': 20, 'high_threshold': 70}))
        self.assertGreater(np.count_nonzero(out), 90)
        self.assertLess(np.count_nonzero(out), 150)
        self.assertEqual(out[30, 30], 0)
        self.assertEqual(out[0, 0], 0)

    def test_contour_boxes_identify_exact_rectangle(self):
        arr = np.zeros((80, 100), dtype=np.uint8)
        arr[20:40, 30:50] = 255
        out = np.asarray(execute(im(arr), 'contour_boxes', {'min_area': 30, 'thickness': 1}))
        self.assertEqual(tuple(out[20, 30]), (25, 235, 95))
        self.assertEqual(tuple(out[39, 49]), (25, 235, 95))
        self.assertEqual(tuple(out[10, 10]), (0, 0, 0))
        self.assertEqual(tuple(out[30, 40]), (255, 255, 255))

    def test_contour_boxes_min_area_and_max_objects(self):
        arr = np.zeros((70, 130), dtype=np.uint8)
        arr[10:30, 10:30] = 255
        arr[10:14, 80:84] = 255
        filtered = np.asarray(execute(im(arr), 'contour_boxes', {'min_area': 25}))
        self.assertEqual(tuple(filtered[10, 10]), (25, 235, 95))
        self.assertEqual(tuple(filtered[10, 80]), (255, 255, 255))
        both = np.asarray(execute(im(arr), 'contour_boxes', {'min_area': 1, 'max_objects': 2}))
        self.assertEqual(tuple(both[10, 80]), (25, 235, 95))
        limited = np.asarray(execute(im(arr), 'contour_boxes', {'min_area': 1, 'max_objects': 1}))
        self.assertEqual(tuple(limited[10, 80]), (255, 255, 255))

    def test_contour_hulls_draws_outline_not_filled(self):
        arr = np.zeros((80, 80), dtype=np.uint8)
        arr[15:60, 15:22] = 255
        arr[50:60, 15:60] = 255
        out = np.asarray(execute(im(arr), 'contour_hulls', {'min_area': 30, 'thickness': 1}))
        self.assertEqual(tuple(out[25, 25]), (0, 0, 0))
        self.assertGreater(np.count_nonzero(np.all(out == [25, 235, 95], axis=-1)), 10)

    def test_contour_overlays_preserve_alpha_and_input(self):
        arr = np.zeros((40, 40, 4), dtype=np.uint8)
        arr[10:30, 10:30, :3] = 255
        arr[..., 3] = np.linspace(0, 255, 40).astype('uint8')[None, :]
        original = arr.copy()
        for key in CONTOURS:
            with self.subTest(method=key):
                out = np.asarray(execute(im(arr), key, {'min_area': 1}))
                self.assertEqual(out.shape, arr.shape)
                np.testing.assert_array_equal(out[..., 3], arr[..., 3])
        np.testing.assert_array_equal(arr, original)

    def test_binary_masks_intentionally_drop_alpha(self):
        src = Image.new('RGBA', (20, 20), (255, 0, 0, 17))
        for key in BINARY:
            with self.subTest(key=key):
                out = execute(src, key)
                self.assertEqual(out.mode, 'L')

    def test_contours_keep_unmodified_original_when_nothing_found(self):
        img = Image.new('RGBA', (20, 20), (40, 60, 80, 120))
        for key in CONTOURS:
            out = execute(img, key, {'min_area': 100})
            np.testing.assert_array_equal(np.asarray(out), np.asarray(img))

    def test_invalid_parameters_rejected_before_opencv(self):
        invalid = [
            ('global_threshold', {'threshold': 256}),
            ('otsu_threshold', {'blur_size': 4}),
            ('adaptive_mean_threshold', {'block_size': 4}),
            ('adaptive_gaussian_threshold', {'block_size': 2}),
            ('erosion', {'kernel_size': 4}),
            ('dilation', {'iterations': 0}),
            ('opening', {'kernel_shape': 'diamond'}),
            ('closing', {'kernel_size': 32}),
            ('morph_gradient', {'kernel_size': 2}),
            ('sobel_edges', {'kernel_size': 4}),
            ('laplacian_edges', {'kernel_size': 2}),
            ('canny_edges', {'low_threshold': 150, 'high_threshold': 150}),
            ('canny_edges', {'blur_size': 4}),
            ('canny_edges', {'aperture_size': 4}),
            ('contour_boxes', {'max_objects': 0}),
            ('contour_hulls', {'min_area': -1}),
            ('box_blur', {'kernel_size': 4}),
            ('high_boost_sharpen', {'amount': 8}),
        ]
        for key, params in invalid:
            with self.subTest(key=key, params=params), self.assertRaises(InvalidParameters):
                execute(self.source, key, params)

    def test_rejects_huge_contour_request(self):
        oversized = Image.new('RGB', (2001, 2000), 'white')
        for key in CONTOURS:
            with self.subTest(key=key), self.assertRaisesRegex(InvalidParameters, '4 млн'):
                execute(oversized, key)

    def test_one_pixel_and_small_images(self):
        for shape in ((1, 1), (2, 3), (5, 7)):
            rng = np.random.default_rng(17)
            src = im(rng.integers(0, 255, shape, dtype=np.uint8))
            for key in S05:
                with self.subTest(shape=shape, key=key):
                    out = execute(src, key)
                    self.assertEqual(out.size, src.size)

    def test_box_blur_reduces_noise_mse_and_preserves_alpha(self):
        rng = np.random.default_rng(19)
        clean = np.full((64, 64, 3), 128, dtype='uint8')
        noisy = np.clip(clean.astype(np.float32) + rng.normal(0, 25, clean.shape), 0, 255).astype('uint8')
        output = np.asarray(execute(im(noisy), 'box_blur', {'kernel_size': 5}))
        self.assertLess(float(np.mean((output.astype(float) - clean)**2)),
                        float(np.mean((noisy.astype(float) - clean)**2)) * 0.15)
        rgba = Image.new('RGBA', (30, 20), (90, 110, 220, 73))
        self.assertEqual(execute(rgba, 'box_blur').getchannel('A').getpixel((3, 4)), 73)

    def test_high_boost_raises_soft_edge_contrast_and_respects_alpha(self):
        arr = np.zeros((30, 80, 4), dtype=np.uint8)
        arr[:, :40, :3] = 40
        arr[:, 40:, :3] = 210
        arr[..., 3] = 137
        src = im(arr).filter(ImageFilter.GaussianBlur(1.0))
        before = np.asarray(src).astype(int)
        out = np.asarray(execute(src, 'high_boost_sharpen', {'radius': 1.5, 'amount': 1.5, 'threshold': 0}))
        self.assertGreater(int(out[15, 41, 0]) - int(out[15, 38, 0]),
                           int(before[15, 41, 0]) - int(before[15, 38, 0]))
        np.testing.assert_array_equal(out[..., 3], before[..., 3])

    def test_new_s04_strength_zero_is_identity(self):
        rng = np.random.default_rng(20)
        arr = rng.integers(0, 255, (15, 17, 4), dtype=np.uint8)
        for method, params in [('box_blur', {'strength': 0}), ('high_boost_sharpen', {'amount': 0})]:
            np.testing.assert_array_equal(np.asarray(execute(im(arr), method, params)), arr)


if __name__ == '__main__':
    unittest.main()
