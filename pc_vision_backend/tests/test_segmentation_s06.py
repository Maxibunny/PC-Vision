"""S06 acceptance on synthetic scenes: deterministic labels, coordinates, alpha, limits."""
import unittest
import io
import base64

import numpy as np
from PIL import Image

from vision.methods import segmentation as s06
from vision.core.executor import execute
from vision.core.image_io import as_data_uri
from vision.core.registry import REGISTRY, catalog, validate_parameters, InvalidParameters

S06 = ("connected_components", "remove_small_objects", "fill_holes", "color_mask_hsv",
       "kmeans_segmentation", "region_growing", "grabcut_foreground", "brightness_alpha",
       "watershed_split")


def im(x):
    return Image.fromarray(np.asarray(x, dtype=np.uint8))


class TestSegmentationS06(unittest.TestCase):
    def setUp(self):
        self.data = np.zeros((96, 120, 3), dtype=np.uint8)
        self.data[10:30, 15:35] = 255
        self.data[50:75, 72:92] = 255
        self.source = im(self.data)

    def test_catalog_contracts_and_presets(self):
        self.assertGreaterEqual(len(REGISTRY), 71)
        self.assertEqual(catalog()['count'], len(REGISTRY))
        for key in S06:
            with self.subTest(method=key):
                method = REGISTRY[key]
                self.assertEqual(method.category, "Сегментация и маски")
                self.assertTrue(method.use_cases)
                self.assertTrue(method.limitations)
                self.assertTrue(method.presets)
                self.assertEqual(method.as_dict()["input_types"], ["IMAGE"])
                for preset in method.presets:
                    validate_parameters(key, preset["parameters"])

    def test_object_count_pure_and_area_is_pixels(self):
        metrics = s06.component_metrics(self.source, min_area=5)
        self.assertEqual(metrics["count"], 2)
        self.assertEqual(metrics["total_area_px"], 20 * 20 + 25 * 20)
        self.assertEqual(metrics["largest_area_px"], 25 * 20)
        self.assertEqual(metrics["shown_count"], 2)
        self.assertEqual(metrics["objects"][0]["x"], 72)
        self.assertEqual(metrics["objects"][0]["y"], 50)
        self.assertEqual(metrics["objects"][0]["width"], 20)
        self.assertEqual(metrics["objects"][0]["height"], 25)

    def test_connected_components_overlay_preserves_alpha(self):
        rgba = np.concatenate((self.data, np.full((96, 120, 1), 120, dtype=np.uint8)), axis=2)
        src = im(rgba)
        copy = np.asarray(src).copy()
        out = execute(src, "connected_components", {"min_area": 20})
        self.assertEqual(out.mode, "RGBA")
        np.testing.assert_array_equal(np.asarray(out)[:, :, 3], rgba[:, :, 3])
        np.testing.assert_array_equal(np.asarray(src), copy)

    def test_connected_components_polarity_and_filtering(self):
        a = np.full((64, 64, 3), 255, dtype=np.uint8)
        a[10:30, 10:30] = 0
        a[42:44, 42:44] = 0
        src = im(a)
        result = s06.component_metrics(src, min_area=30, invert=True)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["total_area_px"], 400)
        self.assertEqual(s06.component_metrics(src, min_area=1, invert=True, max_objects=1)["count"], 2)
        self.assertEqual(s06.component_metrics(src, min_area=1, invert=True, max_objects=1)["shown_count"], 1)

    def test_remove_small_objects_binary(self):
        a = np.zeros((64, 64), dtype=np.uint8)
        a[20:40, 20:40] = 255
        a[3:5, 2:4] = 255
        out = np.asarray(execute(im(a), "remove_small_objects", {"min_area": 10}))
        self.assertEqual(int(np.count_nonzero(out)), 400)
        self.assertEqual(int(out[3, 3]), 0)
        self.assertEqual(set(np.unique(out)), {0, 255})

    def test_fill_holes_excludes_border_connected_background(self):
        a = np.zeros((64, 64), dtype=np.uint8)
        a[8:56, 8:56] = 255
        a[20:26, 30:36] = 0
        a[8:20, 12:14] = 0  # notch connected to outside
        out = np.asarray(execute(im(a), "fill_holes", {"max_hole_area": 50}))
        self.assertEqual(out[22, 32], 255)
        self.assertEqual(out[12, 12], 0)
        self.assertEqual(out[0, 0], 0)

    def test_hsv_wraparound_red_both_sides(self):
        import cv2
        hsv = np.array([[[1, 255, 255], [178, 255, 255], [60, 255, 255], [10, 20, 255]]], dtype=np.uint8)
        rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
        result = np.asarray(execute(im(rgb), "color_mask_hsv",
                         {"hue_min": 170, "hue_max": 10, "saturation_min": 100}))
        np.testing.assert_array_equal(result, [[255, 255, 0, 0]])

    def test_hsv_invalid_s_v_range(self):
        for params in ({"saturation_min": 200, "saturation_max": 100},
                       {"value_min": 250, "value_max": 10}):
            with self.subTest(params=params), self.assertRaises(InvalidParameters):
                validate_parameters("color_mask_hsv", params)

    def test_kmeans_colors_deterministic_preserve_palette(self):
        a = np.zeros((50, 60, 3), dtype=np.uint8)
        a[:, :20, :] = [250, 30, 50]
        a[:, 20:40, :] = [25, 240, 50]
        a[:, 40:, :] = [15, 30, 235]
        img = im(a)
        out1 = np.asarray(execute(img, "kmeans_segmentation", {"clusters": 3}))
        out2 = np.asarray(execute(img, "kmeans_segmentation", {"clusters": 3}))
        np.testing.assert_array_equal(out1, out2)
        np.testing.assert_array_equal(out1, a)
        np.testing.assert_array_equal(np.asarray(img), a)

    def test_kmeans_alpha_preserved_and_grayscale_supported(self):
        a = np.zeros((30, 30, 4), dtype=np.uint8)
        a[:15, :, :3] = (100, 20, 5)
        a[15:, :, :3] = (100, 150, 20)
        a[:, :, 3] = np.arange(30, dtype=np.uint8)[:, None] * 8
        out = np.asarray(execute(im(a), "kmeans_segmentation", {"clusters": 2}))
        np.testing.assert_array_equal(out[..., 3], a[..., 3])
        self.assertEqual(execute(Image.new("L", (20, 20), 80), "kmeans_segmentation").mode, "RGB")

    def test_region_grow_fixed_point_with_image_percent_coords(self):
        a = np.zeros((80, 100, 3), dtype=np.uint8)
        a[:, :50] = (80, 90, 100)
        a[:, 50:] = (150, 160, 170)
        out = np.asarray(execute(im(a), "region_growing",
                      {"seed_x_percent": 25, "seed_y_percent": 50, "tolerance": 10}))
        self.assertEqual(int(np.count_nonzero(out)), 80 * 50)
        self.assertEqual(out[5, 5], 255)
        self.assertEqual(out[5, 95], 0)

    def test_region_connectivity_exact_4_vs_8(self):
        a = np.zeros((15, 15), dtype=np.uint8)
        a[5, 5] = a[6, 6] = 255
        b = execute(im(a), "region_growing", {"seed_x_percent": 5 / 14 * 100,
                      "seed_y_percent": 5 / 14 * 100, "tolerance": 0, "connectivity": 8})
        c = execute(im(a), "region_growing", {"seed_x_percent": 5 / 14 * 100,
                      "seed_y_percent": 5 / 14 * 100, "tolerance": 0, "connectivity": 4})
        self.assertEqual(np.count_nonzero(b), 2)
        self.assertEqual(np.count_nonzero(c), 1)

    def test_grabcut_is_rgba_and_alpha_transparency(self):
        a = np.full((110, 110, 3), (20, 20, 210), dtype=np.uint8)
        a[32:80, 32:80] = (240, 230, 50)
        result = np.asarray(execute(im(a), "grabcut_foreground",
                     {"rect_left": 20, "rect_top": 20, "rect_right": 80, "rect_bottom": 80}))
        self.assertEqual(result.shape, (110, 110, 4))
        self.assertEqual(result[0, 0, 3], 0)
        self.assertGreater(result[55, 55, 3], 128)
        self.assertTrue(set(np.unique(result[..., 3])).issubset({0, 255}))

    def test_grabcut_preserves_source_alpha(self):
        a = np.full((70, 70, 4), (20, 20, 200, 100), dtype=np.uint8)
        a[25:45, 25:45, :3] = (250, 240, 30)
        out = np.asarray(execute(im(a), "grabcut_foreground",
                   {"rect_left": 20, "rect_top": 20, "rect_right": 80, "rect_bottom": 80}))
        self.assertLessEqual(int(out[..., 3].max()), 100)
        np.testing.assert_array_equal(np.asarray(im(a)), a)

    def test_brightness_alpha_color_and_original_alpha(self):
        src = im([[[255, 255, 255, 140], [0, 0, 0, 140], [127, 127, 127, 140]]])
        out = np.asarray(execute(src, "brightness_alpha", {"threshold": 127, "softness": 0}))
        self.assertEqual(out[..., 3].tolist()[0], [140, 0, 0])
        inv = np.asarray(execute(src, "brightness_alpha",
                        {"threshold": 127, "softness": 0, "invert": True}))
        self.assertEqual(inv[..., 3].tolist()[0], [0, 140, 140])

    def test_grabcut_invalid_rectangle_parameters(self):
        for params in ({"rect_left": 90, "rect_right": 10},
                       {"rect_top": 95, "rect_bottom": 96},
                       {"rect_top": 80, "rect_bottom": 20}):
            with self.subTest(params=params), self.assertRaises(InvalidParameters):
                validate_parameters("grabcut_foreground", params)

    def test_invalid_connectivity_rejected(self):
        for key in ("connected_components", "remove_small_objects", "fill_holes", "region_growing"):
            with self.subTest(key=key), self.assertRaises(InvalidParameters):
                validate_parameters(key, {"connectivity": 5})

    def test_watershed_draws_internal_boundaries_on_touching_disks(self):
        import cv2
        arr = np.zeros((120, 160, 3), dtype=np.uint8)
        cv2.circle(arr, (55, 60), 30, (230, 230, 230), -1)
        cv2.circle(arr, (105, 60), 30, (230, 230, 230), -1)
        out = np.asarray(execute(im(arr), "watershed_split"))
        boundary = np.all(out == (240, 50, 60), axis=2)
        self.assertGreater(int(np.count_nonzero(boundary)), 30)
        self.assertEqual(int(boundary[0, 0]), 0)

    def test_watershed_constant_does_not_crash_and_preserves_alpha(self):
        black = Image.new("RGBA", (40, 40), (0, 0, 0, 150))
        out = execute(black, "watershed_split")
        np.testing.assert_array_equal(np.asarray(out), np.asarray(black))
        self.assertEqual(out.mode, "RGBA")

    def test_lossless_export_mask_and_transparency(self):
        mask = execute(self.source, "remove_small_objects")
        alpha = execute(self.source, "brightness_alpha")
        for result in (mask, alpha):
            uri = as_data_uri(result, force_png=result.mode == "L")
            self.assertTrue(uri.startswith("data:image/png;base64,"))
            decoded = Image.open(io.BytesIO(base64.b64decode(uri.split(',', 1)[1])))
            np.testing.assert_array_equal(np.asarray(decoded), np.asarray(result))

    def test_invisible_pixels_are_not_objects(self):
        a = np.zeros((40, 40, 4), dtype=np.uint8)
        a[10:30, 10:30, :3] = (255, 0, 0)
        a[10:30, 10:30, 3] = 255
        a[0:5, 0:5, :3] = (255, 0, 0)  # hidden red in alpha=0
        src = im(a)
        metrics = s06.component_metrics(src, threshold=30, min_area=1)
        self.assertEqual(metrics["count"], 1)
        self.assertEqual(metrics["total_area_px"], 400)
        hsv = np.asarray(execute(src, "color_mask_hsv", {"saturation_min": 50}))
        self.assertEqual(hsv[2, 2], 0)
        self.assertEqual(hsv[20, 20], 255)
        region = np.asarray(execute(src, "region_growing", {"seed_x_percent": 2,
                 "seed_y_percent": 2, "tolerance": 0}))
        self.assertEqual(np.count_nonzero(region), 0)

    def test_limit_guards_before_large_allocations(self):
        large = Image.new("RGB", (1550, 1550), (200, 200, 200))
        with self.assertRaises(InvalidParameters):
            execute(large, "kmeans_segmentation")
        with self.assertRaises(InvalidParameters):
            execute(large, "grabcut_foreground")


if __name__ == "__main__":
    unittest.main()
