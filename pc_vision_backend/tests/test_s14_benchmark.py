import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from vision.ai.benchmark import CANDIDATES, SCENARIOS, template_rows, parse_recommendation, load_cases, baseline_rule


class TestS14Benchmark(unittest.TestCase):
    def test_60_unlabelled_cases_not_claimed_results(self):
        cases = template_rows()
        self.assertEqual(len(cases), 60)
        self.assertEqual(len({x["case_id"] for x in cases}), 60)
        self.assertEqual(set(x["category"] for x in cases), set(SCENARIOS))
        self.assertTrue(all(x["allowed_methods"] == [] and x["verified_by"] == "" for x in cases))

    def test_reject_unlabelled_benchmark(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            Image.new("RGB", (32, 32), "red").save(root / "image.png")
            cases = template_rows()
            for row in cases:
                row["image"] = "image.png"
            path = root / "case.jsonl"
            path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in cases), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "не размечены"):
                load_cases(path)
            for row in cases:
                row["allowed_methods"] = ["canny_edges"]
                row["verified_by"] = "manual label"
            path.write_text("\n".join(json.dumps(row) for row in cases), encoding="utf-8")
            self.assertEqual(len(load_cases(path)), 60)

    def test_no_arbitrary_methods_or_parameters(self):
        for text in ['{"method_id": "os.system", "reason":"unsafe"}',
                     '{"method_id":"blur", "reason":"wrong alias"}',
                     'this is not JSON',
                     '{"method_id":"resize", "parameters":{"path":"C:\\\\Windows"}}']:
            with self.subTest(text=text):
                self.assertFalse(parse_recommendation(text)[0])
        self.assertIn("resize", CANDIDATES)

    def test_baseline_is_conservative_and_never_executes(self):
        self.assertEqual(baseline_rule("Убери шум"), "nlm_denoise")
        self.assertEqual(baseline_rule("Найди границы"), "canny_edges")
        self.assertIsNone(baseline_rule("Как дела?"))

    def test_valid_method_and_parameters(self):
        valid, method, params = parse_recommendation('{"method_id":"auto_photo_fix", "reason":"test", "parameters":{}}')
        self.assertTrue(valid)
        self.assertEqual(method, "auto_photo_fix")
        self.assertEqual(params, {})


if __name__ == '__main__':
    unittest.main()
