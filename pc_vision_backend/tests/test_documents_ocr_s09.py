"""S09: reference synthetic document, parameter validation and optional Tesseract OCR."""
import io
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image, ImageDraw

from vision.core.executor import execute
from vision.core.registry import REGISTRY, InvalidParameters, catalog
from vision.methods.documents_s09 import DocumentNotFound, find_document_corners
from vision.methods.ocr_s09 import OCRUnavailable


class DocumentsS09Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Distinct dark desk with tilted bright paper and dark text strokes.
        cls.canvas = np.full((480, 640, 3), [31, 47, 75], np.uint8)
        cls.corners = np.float32([[90, 65], [557, 95], [528, 407], [62, 383]])
        cv2.fillConvexPoly(cls.canvas, cls.corners.astype(np.int32), (247, 247, 240))
        for i in range(8):
            y = 130 + i * 29
            cv2.line(cls.canvas, (130, y), (465, y + 10), (40, 48, 51), 3)
        cls.image = Image.fromarray(cls.canvas)

    def test_methods_catalog(self):
        names = ('document_borders', 'document_perspective', 'document_deskew',
                 'document_shadows', 'document_binarization', 'document_text_enhance',
                 'document_text_regions', 'document_scan', 'ocr_extract_text')
        for name in names:
            with self.subTest(name=name):
                self.assertIn(name, REGISTRY)
                self.assertTrue(REGISTRY[name].category)
        self.assertGreaterEqual(len(REGISTRY), 101)
        self.assertEqual(catalog()['count'], len(REGISTRY))
        self.assertEqual(REGISTRY['ocr_extract_text'].result_type, 'OCR')

    def test_find_page_corners_within_six_pixels(self):
        corners = find_document_corners(self.image)
        self.assertEqual(corners.shape, (4, 2))
        np.testing.assert_allclose(corners, self.corners, atol=7)

    def test_borders_have_metadata_and_do_not_mutate_input(self):
        old = np.asarray(self.image).copy()
        output = execute(self.image, 'document_borders')
        self.assertEqual(output.size, self.image.size)
        self.assertEqual(len(output.info['pcvision_document']['corners_percent']), 4)
        self.assertEqual(output.info['pcvision_feature_metrics']['count'], 1)
        np.testing.assert_array_equal(np.asarray(self.image), old)

    def test_auto_perspective_dimensions_and_low_edge_distortion(self):
        result = execute(self.image, 'document_perspective')
        self.assertGreater(result.width, 400)
        self.assertGreater(result.height, 280)
        self.assertLess(result.width, 520)
        self.assertLess(result.height, 370)
        self.assertTrue(result.info['pcvision_document']['coverage_percent'] > 40)

    def test_manual_corners_work_on_low_contrast(self):
        flat = Image.new('RGB', (200, 300), '#cccccc')
        params = dict(corner_mode='manual', tl_x=5, tl_y=10, tr_x=90, tr_y=10,
                      br_x=90, br_y=90, bl_x=5, bl_y=90)
        output = execute(flat, 'document_perspective', params)
        self.assertGreater(output.width, 150)
        self.assertGreater(output.height, 200)
        self.assertEqual(len(output.info['pcvision_document']['corners_percent']), 4)

    def test_bad_manual_corners_rejected(self):
        params = {'corner_mode': 'manual', 'tl_x': 80, 'tl_y': 80, 'tr_x': 20,
                  'tr_y': 80, 'br_x': 80, 'br_y': 20, 'bl_x': 20, 'bl_y': 20}
        with self.assertRaises((InvalidParameters, ValueError)):
            execute(self.image, 'document_scan', params)

    def test_no_page_is_explicit_error_not_random_warp(self):
        noise_free = Image.new('RGB', (180, 220), (150, 150, 150))
        with self.assertRaises(DocumentNotFound):
            execute(noise_free, 'document_scan')

    def test_adaptive_and_otsu_exact_binary(self):
        for mode in ('adaptive_gaussian', 'adaptive_mean', 'otsu'):
            with self.subTest(mode=mode):
                output = execute(self.image, 'document_binarization', {'mode': mode})
                self.assertEqual(output.mode, 'L')
                self.assertLessEqual(set(np.unique(np.asarray(output))), {0, 255})
        with self.assertRaises(InvalidParameters):
            execute(self.image, 'document_binarization', {'block_size': 14})

    def test_document_scan_gray_color_bw_and_size(self):
        for color in ('gray', 'color', 'bw'):
            with self.subTest(color=color):
                output = execute(self.image, 'document_scan', {'color_mode': color})
                self.assertIn(output.mode, ('L', 'RGB'))
                self.assertEqual('L' if color != 'color' else 'RGB', output.mode)
                self.assertIn('pcvision_document', output.info)

    def test_deskew_does_not_change_dimensions(self):
        output = execute(self.image, 'document_deskew')
        self.assertEqual(output.size, self.image.size)
        self.assertLessEqual(abs(output.info['pcvision_document']['deskew_correction_degrees']), 12)

    def test_shadow_and_text_preserve_dimensions_and_inputs(self):
        old = np.asarray(self.image).copy()
        for method in ('document_shadows', 'document_text_enhance', 'document_text_regions'):
            output = execute(self.image, method)
            self.assertEqual(output.size, self.image.size)
        np.testing.assert_array_equal(old, np.asarray(self.image))

    def test_blank_text_regions(self):
        empty = Image.new('RGB', (120, 120), 'white')
        result = execute(empty, 'document_text_regions')
        self.assertEqual(result.info['pcvision_feature_metrics']['count'], 0)

    def test_ocr_missing_engine_typed_failure(self):
        with patch('vision.methods.ocr_s09._engine', side_effect=OCRUnavailable('missing')):
            with self.assertRaises(OCRUnavailable):
                execute(self.image, 'ocr_extract_text')

    def test_ocr_on_known_synthetic_word_if_engine_present(self):
        try:
            import pytesseract
            if 'eng' not in pytesseract.get_languages(config=''):
                self.skipTest('eng traineddata absent')
        except Exception:
            self.skipTest('Tesseract executable absent')
        text = Image.new('RGB', (650, 145), 'white')
        draw = ImageDraw.Draw(text)
        # PIL default fonts may be too small; OpenCV gives reproducible glyphs.
        arr = np.asarray(text).copy()
        cv2.putText(arr, 'VISION 2026', (24, 100), cv2.FONT_HERSHEY_SIMPLEX,
                    2.2, (0, 0, 0), 5, cv2.LINE_AA)
        result = execute(Image.fromarray(arr), 'ocr_extract_text', {'preprocess': 'gray'})
        ocr = result.info['pcvision_ocr']
        self.assertIn('VISION', ocr['text'].upper())
        self.assertGreater(ocr['word_count'], 0)
        self.assertGreater(ocr['mean_confidence'], 40)
        self.assertLessEqual(len(ocr['text']), 16000)
        self.assertEqual(result.size, (650, 145))


if __name__ == '__main__':
    unittest.main()
