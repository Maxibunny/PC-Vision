"""S08: tests of actual OpenCV detectors, parameters, metadata and pixel geometry."""
import unittest

import cv2
import numpy as np
from PIL import Image, ImageDraw

from vision.core.executor import execute
from vision.core.registry import REGISTRY, InvalidParameters, catalog
from vision.methods import features_s08


class FeatureStageTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("RGB", (256, 220), "black")
        d = ImageDraw.Draw(self.image)
        d.rectangle((20, 25, 98, 137), fill="white")
        d.ellipse((146, 60, 217, 131), fill="white")
        d.line((12, 194, 230, 194), fill="white", width=3)

    def test_new_methods_registered(self):
        ids = ("harris_corners", "shi_tomasi_corners", "fast_features", "orb_features",
               "akaze_features", "sift_features", "hough_lines", "hough_circles", "shape_analysis")
        self.assertGreaterEqual(len(REGISTRY), 92)
        for item in ids:
            with self.subTest(item=item):
                self.assertIn(item, REGISTRY)
                metadata = REGISTRY[item].as_dict()
                self.assertEqual(metadata["output_types"], ["OVERLAY"])
                self.assertTrue(metadata["use_cases"])
                self.assertTrue(metadata["limitations"])
                self.assertTrue(metadata["parameters"])
        self.assertEqual(catalog()["count"], len(REGISTRY))

    def test_every_detector_returns_same_size_and_metadata(self):
        for item in ("harris_corners", "shi_tomasi_corners", "fast_features", "orb_features",
                     "akaze_features", "sift_features", "hough_lines", "hough_circles", "shape_analysis"):
            if item == "sift_features" and not hasattr(cv2, "SIFT_create"):
                continue
            with self.subTest(method=item):
                out = execute(self.image, item)
                self.assertEqual(out.size, self.image.size)
                self.assertEqual(out.mode, "RGB")
                m = out.info["pcvision_feature_metrics"]
                self.assertGreaterEqual(m["count"], m["drawn_count"])
                self.assertGreaterEqual(m["drawn_count"], 0)
                self.assertEqual(m["units"], "px")
                self.assertIsInstance(m["details"], list)

    def test_harris_detects_square_corners(self):
        m = execute(self.image, "harris_corners").info["pcvision_feature_metrics"]
        self.assertGreaterEqual(m["count"], 4)

    def test_shi_tomasi_detects_corners(self):
        m = execute(self.image, "shi_tomasi_corners").info["pcvision_feature_metrics"]
        self.assertGreaterEqual(m["count"], 4)

    def test_orb_detects_features(self):
        m = execute(self.image, "orb_features").info["pcvision_feature_metrics"]
        self.assertGreater(m["count"], 0)

    def test_akaze_detects_features(self):
        m = execute(self.image, "akaze_features").info["pcvision_feature_metrics"]
        self.assertGreater(m["count"], 0)

    @unittest.skipUnless(hasattr(cv2, "SIFT_create"), "OpenCV built without SIFT")
    def test_sift_detects_features(self):
        m = execute(self.image, "sift_features").info["pcvision_feature_metrics"]
        self.assertGreater(m["count"], 0)

    def test_hough_lines_detects_long_segment(self):
        m = execute(self.image, "hough_lines", {
            "votes": 20, "min_line_length": 80, "max_line_gap": 3
        }).info["pcvision_feature_metrics"]
        self.assertGreater(m["count"], 0)

    def test_hough_circle_detects_clean_circle(self):
        circle = Image.new("RGB", (180, 180), "black")
        ImageDraw.Draw(circle).ellipse((48, 48, 132, 132), outline="white", width=3)
        m = execute(circle, "hough_circles", {
            "min_radius": 30, "max_radius": 50, "accumulator_threshold": 15,
        }).info["pcvision_feature_metrics"]
        self.assertGreaterEqual(m["count"], 1)

    def test_shape_analysis_counts_and_area_in_pixels(self):
        m = execute(self.image, "shape_analysis", {"min_area": 150}).info["pcvision_feature_metrics"]
        self.assertEqual(m["count"], 3)
        measures = {v["label"]: v["value"] for v in m["details"]}
        self.assertGreaterEqual(int(measures["Прямоугольники"]), 1)
        self.assertEqual(measures["Площадь"], "px² (контурная)")

    def test_invert_dark_figures(self):
        image = Image.new("RGB", (120, 120), "white")
        ImageDraw.Draw(image).rectangle((25, 25, 95, 95), fill="black")
        result = execute(image, "shape_analysis", {"foreground_dark": True, "min_area": 30})
        self.assertEqual(result.info["pcvision_feature_metrics"]["count"], 1)

    def test_drawing_limit_preserves_detected_count(self):
        m = execute(self.image, "hough_lines", {"votes": 12, "max_lines": 1}).info["pcvision_feature_metrics"]
        self.assertGreater(m["count"], 1)
        self.assertEqual(m["drawn_count"], 1)

    def test_tiny_images_do_not_crash(self):
        for dimensions in ((1, 1), (8, 8), (16, 16)):
            image = Image.new("RGB", dimensions, "white")
            for method in ("harris_corners", "shi_tomasi_corners", "fast_features",
                           "orb_features", "akaze_features", "sift_features", "hough_lines",
                           "hough_circles", "shape_analysis"):
                if method == "sift_features" and not hasattr(cv2, "SIFT_create"):
                    continue
                with self.subTest(dimensions=dimensions, method=method):
                    self.assertEqual(execute(image, method).size, dimensions)

    def test_blank_images_do_not_crash(self):
        plain = Image.new("RGB", (96, 96), (120, 120, 120))
        for method in ("harris_corners", "shi_tomasi_corners", "fast_features",
                       "orb_features", "akaze_features", "sift_features", "hough_lines"):
            if method == "sift_features" and not hasattr(cv2, "SIFT_create"):
                continue
            with self.subTest(method=method):
                m = execute(plain, method).info["pcvision_feature_metrics"]
                self.assertEqual(m["count"], 0)

    def test_completely_transparent_rgba_no_visible_annotation(self):
        image = Image.new("RGBA", (100, 100), (255, 0, 0, 0))
        for method in ("harris_corners", "orb_features", "hough_lines", "shape_analysis"):
            with self.subTest(method=method):
                result = execute(image, method)
                self.assertEqual(result.mode, "RGBA")
                self.assertEqual(result.getchannel("A").getextrema(), (0, 0))
                self.assertEqual(result.info["pcvision_feature_metrics"]["count"], 0)

    def test_partial_transparency_preserved(self):
        image = self.image.convert("RGBA")
        image.putalpha(Image.fromarray(np.tile(np.linspace(0, 255, image.width, dtype=np.uint8), (image.height, 1)), "L"))
        original_alpha = np.asarray(image.getchannel("A")).copy()
        for method in ("harris_corners", "orb_features", "hough_lines", "shape_analysis"):
            with self.subTest(method=method):
                out = execute(image, method)
                np.testing.assert_array_equal(np.asarray(out.getchannel("A")), original_alpha)

    def test_input_image_never_modified(self):
        before = self.image.tobytes()
        for method in ("harris_corners", "shi_tomasi_corners", "fast_features", "orb_features",
                       "akaze_features", "hough_lines", "hough_circles", "shape_analysis"):
            execute(self.image, method)
            self.assertEqual(self.image.tobytes(), before)

    def test_invalid_hough_line_thresholds(self):
        for args in ({"canny_low": 120, "canny_high": 120}, {"canny_low": 180, "canny_high": 80}):
            with self.assertRaises(InvalidParameters):
                execute(self.image, "hough_lines", args)

    def test_invalid_hough_circle_radii(self):
        for args in ({"min_radius": 80, "max_radius": 30}, {"min_radius": 20, "max_radius": 20}):
            with self.assertRaises(InvalidParameters):
                execute(self.image, "hough_circles", args)

    def test_invalid_harris_sobel_kernel(self):
        with self.assertRaises(InvalidParameters):
            execute(self.image, "harris_corners", {"aperture_size": 4})

    def test_invalid_unsupported_parameter(self):
        with self.assertRaises(InvalidParameters):
            execute(self.image, "orb_features", {"file_path": "../../secret.txt"})

    def test_parameter_limits(self):
        cases = [
            ("orb_features", {"max_keypoints": 900000}),
            ("sift_features", {"contrast_threshold": 0.0}),
            ("hough_lines", {"max_lines": 99999}),
            ("shape_analysis", {"epsilon_percent": -1}),
        ]
        for method, values in cases:
            with self.subTest(method=method), self.assertRaises(InvalidParameters):
                execute(self.image, method, values)

    def test_roi_size_limit_before_execution(self):
        oversized = Image.new("RGB", (2010, 1010))
        with self.assertRaises(InvalidParameters):
            execute(oversized, "sift_features")

    def test_harris_repeatability(self):
        a = execute(self.image, "harris_corners")
        b = execute(self.image, "harris_corners")
        self.assertEqual(a.info["pcvision_feature_metrics"], b.info["pcvision_feature_metrics"])
        self.assertEqual(a.tobytes(), b.tobytes())

    def test_external_contours_not_internal_holes(self):
        image = Image.new("RGB", (160, 160), "black")
        ImageDraw.Draw(image).rectangle((10, 10, 140, 140), fill="white")
        ImageDraw.Draw(image).rectangle((45, 45, 105, 105), fill="black")
        result = execute(image, "shape_analysis")
        self.assertEqual(result.info["pcvision_feature_metrics"]["count"], 1)


if __name__ == "__main__":
    unittest.main()
