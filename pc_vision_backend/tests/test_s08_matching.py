"""S08/2: reproducible textured planar correspondences and failure boundaries."""
import unittest

import cv2
import numpy as np
from PIL import Image

from vision.core.executor import execute
from vision.core.registry import REGISTRY, InvalidParameters, catalog
from vision.methods.image_matching import RegistrationFailed, calculate_matches


class PairedImageMatchingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(610)
        canvas = np.full((320, 360, 3), 225, np.uint8)
        for i in range(100):
            x, y = map(int, rng.integers([14, 14], [340, 305]))
            radius = int(rng.integers(3, 13))
            color = tuple(int(v) for v in rng.integers(5, 215, size=3))
            cv2.circle(canvas, (x, y), radius, color, int(rng.integers(1, 4)))
        for i in range(25):
            x, y = map(int, rng.integers([15, 20], [330, 305]))
            cv2.putText(canvas, str(i), (x, y), cv2.FONT_HERSHEY_SIMPLEX,
                        0.55, (20, 30, 40), 1, cv2.LINE_AA)
        cls.first = Image.fromarray(canvas)
        cls.shift = (13, 9)
        matrix = np.array([[1, 0, cls.shift[0]], [0, 1, cls.shift[1]],
                           [0, 0, 1]], np.float64)
        cls.second = Image.fromarray(cv2.warpPerspective(canvas, matrix,
                              (360, 320), borderValue=(245, 245, 245)))

    def test_paired_catalog_and_count(self):
        self.assertGreaterEqual(len(REGISTRY), 92)
        self.assertEqual(catalog()['count'], len(REGISTRY))
        for key in ('match_orb', 'match_akaze', 'match_sift', 'align_homography'):
            with self.subTest(key=key):
                meta = REGISTRY[key].as_dict()
                self.assertEqual(meta['input_types'], ['IMAGE', 'REFERENCE_IMAGE'])
                self.assertEqual(meta['category'], 'Сопоставление изображений')
                self.assertEqual(meta['output_types'], ['OVERLAY'])
                self.assertGreater(len(meta['parameters']), 0)

    def test_pair_required(self):
        for key in ('match_orb', 'match_akaze', 'match_sift', 'align_homography'):
            with self.subTest(key=key), self.assertRaises(InvalidParameters):
                execute(self.first, key)

    def test_pair_matches_and_direction(self):
        matches = calculate_matches(self.first, self.second, max_features=1200)
        self.assertIsNotNone(matches.homography)
        self.assertGreaterEqual(int(matches.inliers.sum()), 30)
        self.assertLess(matches.reprojection_median_px, 2)
        # B is shifted +13,+9; transform B -> A must shift -13,-9.
        transformed = cv2.perspectiveTransform(np.array([[[150.0, 125.0]]], np.float32),
                                               matches.homography)[0, 0]
        np.testing.assert_allclose(transformed, [137, 116], atol=2)

    def test_perspective_geometry_not_only_translation(self):
        transform = np.float64([[1.03, 0.018, 11], [0.014, 0.98, 6], [0.00011, -0.00010, 1]])
        b = Image.fromarray(cv2.warpPerspective(np.asarray(self.first), transform,
                             self.first.size, borderValue=(220, 220, 220)))
        match = calculate_matches(self.first, b, max_features=1400)
        self.assertIsNotNone(match.homography)
        self.assertGreater(int(match.inliers.sum()), 30)
        projected = cv2.perspectiveTransform(np.float32([[[130, 140]]]), match.homography)[0, 0]
        expected = cv2.perspectiveTransform(np.float32([[[130, 140]]]), np.linalg.inv(transform))[0, 0]
        np.testing.assert_allclose(projected, expected, atol=3)

    def test_all_match_visualizers(self):
        for key in ('match_orb', 'match_akaze', 'match_sift'):
            if key == 'match_sift' and not hasattr(cv2, 'SIFT_create'):
                continue
            with self.subTest(key=key):
                out = execute(self.first, key, secondary_image=self.second)
                self.assertEqual(out.size, (720, 320))
                meta = out.info['pcvision_feature_metrics']
                self.assertEqual(meta['kind'], 'matches')
                self.assertGreater(meta['count'], 25)
                self.assertLessEqual(meta['drawn_count'], 120)
                self.assertIn('RANSAC inliers', [v['label'] for v in meta['details']])

    def test_alignment_output_and_accuracy(self):
        out = execute(self.first, 'align_homography', secondary_image=self.second)
        self.assertEqual(out.size, self.first.size)
        self.assertEqual(out.mode, 'RGBA')
        self.assertEqual(out.getpixel((359, 319))[3], 0)
        self.assertEqual(out.info['pcvision_feature_metrics']['kind'], 'alignment')
        a = np.asarray(self.first.convert('RGB'), dtype=np.float32)
        b = np.asarray(out.convert('RGBA'), dtype=np.uint8)
        valid = b[..., 3] >= 250
        mae = np.abs(a[valid] - b[valid, :3]).mean()
        self.assertLess(mae, 16, 'Warped image should agree with reference on overlap')

    def test_overlay_and_difference_modes(self):
        for mode in ('overlay', 'difference'):
            out = execute(self.first, 'align_homography', {'mode': mode},
                          secondary_image=self.second)
            self.assertEqual(out.mode, 'RGBA')
            self.assertEqual(out.size, self.first.size)
            self.assertGreater(out.info['pcvision_feature_metrics']['drawn_count'], 10)
        difference = execute(self.first, 'align_homography', {'mode': 'difference'},
                             secondary_image=self.second)
        diff = np.asarray(difference)
        valid = diff[..., 3] > 0
        self.assertLess(float(np.median(diff[..., :3][valid])), 10)

    def test_originals_not_modified(self):
        a, b = self.first.tobytes(), self.second.tobytes()
        for method in ('match_orb', 'align_homography'):
            execute(self.first, method, secondary_image=self.second)
        self.assertEqual(self.first.tobytes(), a)
        self.assertEqual(self.second.tobytes(), b)

    def test_blank_inputs_fail_gracefully_for_alignment(self):
        blank = Image.new('RGB', (200, 200), (110, 120, 130))
        out = execute(blank, 'match_orb', secondary_image=blank)
        self.assertEqual(out.info['pcvision_feature_metrics']['count'], 0)
        self.assertEqual(out.info['pcvision_feature_metrics']['drawn_count'], 0)
        with self.assertRaises(RegistrationFailed):
            execute(blank, 'align_homography', secondary_image=blank)

    def test_transparent_images_do_not_match_hidden_content(self):
        image = self.first.convert('RGBA')
        image.putalpha(0)
        out = execute(image, 'match_orb', secondary_image=image)
        self.assertEqual(out.info['pcvision_feature_metrics']['count'], 0)

    def test_validation_and_limits(self):
        for params in ({'ratio': 0.1}, {'max_features': 99999},
                       {'ransac_threshold': 0}, {'show_inliers_only': True},
                       {'max_matches': -1}):
            with self.subTest(params=params), self.assertRaises(InvalidParameters):
                execute(self.first, 'match_orb', params, secondary_image=self.second)
        oversize = Image.new('RGB', (1600, 1400), (0, 0, 0))
        with self.assertRaises(InvalidParameters):
            execute(oversize, 'match_orb', secondary_image=self.second)

    def test_inlier_count_semantics(self):
        out = execute(self.first, 'match_orb', {'max_matches': 10}, secondary_image=self.second)
        m = out.info['pcvision_feature_metrics']
        self.assertEqual(m['drawn_count'], 10)
        self.assertGreater(m['count'], 10)


if __name__ == '__main__':
    unittest.main()
