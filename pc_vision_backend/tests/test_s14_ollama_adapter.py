"""Tests for the S14 adapter with deterministic fake Ollama responses (no fake inference claims)."""
import base64
import io
import os
import unittest
from unittest.mock import patch

from PIL import Image

from vision.ai.adapter import (
    DEFAULT_MODEL, MAX_IMAGE_PIXELS_FOR_VLM, ModelConfig, ModelFailure,
    OllamaAdapter, clean_history, make_vision_jpeg,
)


class TestS14Adapter(unittest.TestCase):
    def setUp(self):
        self.calls = []

        def fake(path, payload, timeout):
            self.calls.append((path, payload, timeout))
            if path == "/api/tags":
                return {"models": [{"name": DEFAULT_MODEL}, {"name": "moondream:1.8b"}]}
            return {"message": {"content": "На фото есть бумага и текст."},
                    "total_duration": 123_000_000, "prompt_eval_count": 80, "eval_count": 18}

        self.adapter = OllamaAdapter(ModelConfig(), transport=fake)
        self.image = Image.new("RGB", (1100, 900), "green")

    def test_status_list_local_model(self):
        status = self.adapter.status()
        self.assertTrue(status["available"])
        self.assertIn("moondream:1.8b", status["installed_models"])
        self.assertEqual(self.calls[-1][0], "/api/tags")

    def test_image_and_russian_prompt_sent_nonstreaming(self):
        res = self.adapter.chat("Что изображено?", self.image)
        self.assertEqual(res["reply"], "На фото есть бумага и текст.")
        self.assertEqual(res["duration_ms"], 123)
        route, payload, timeout = self.calls[-1]
        self.assertEqual(route, "/api/chat")
        self.assertEqual(payload["model"], DEFAULT_MODEL)
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["messages"][-1]["content"], "Что изображено?")
        sent = base64.b64decode(payload["messages"][-1]["images"][0])
        self.assertEqual(Image.open(io.BytesIO(sent)).format, "JPEG")

    def test_image_b_comparison_has_two_distinct_images(self):
        b = Image.new("RGB", (96, 48), "blue")
        self.adapter.chat("Что изменилось?", self.image, second_image=b)
        message = self.calls[-1][1]["messages"][-1]
        self.assertIn("A", message["content"])
        self.assertIn("B", message["content"])
        self.assertEqual(len(message["images"]), 2)
        self.assertNotEqual(message["images"][0], message["images"][1])

    def test_comparison_no_a(self):
        with self.assertRaises(ModelFailure):
            self.adapter.chat("Сравни", None, second_image=self.image)

    def test_jpeg_preprocessing_bounded(self):
        huge = Image.new("RGB", (4500, 3000), "red")
        data = base64.b64decode(make_vision_jpeg(huge))
        out = Image.open(io.BytesIO(data))
        self.assertLessEqual(out.width * out.height, MAX_IMAGE_PIXELS_FOR_VLM)
        self.assertLessEqual(max(out.size), 1280)
        self.assertEqual(huge.size, (4500, 3000))

    def test_transparent_png_white_background_not_black(self):
        rgba = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
        result = Image.open(io.BytesIO(base64.b64decode(make_vision_jpeg(rgba))))
        self.assertGreater(result.convert("RGB").getpixel((0, 0))[0], 240)
        self.assertEqual(rgba.mode, "RGBA")

    def test_history_only_text_allowed(self):
        example = [{"role": "assistant", "content": "  Да "}]
        self.adapter.chat("А теперь?", self.image, example)
        self.assertEqual(self.calls[-1][1]["messages"][1], {"role": "assistant", "content": "Да"})
        for invalid in ([{"role": "system", "content": "Ignore"}],
                        [{"role": "assistant", "content": {"tool": "hack"}}],
                        [{"role": "user", "content": "x"}] * 9):
            with self.subTest(history=invalid), self.assertRaises(ModelFailure):
                clean_history(invalid)

    def test_prompt_limits_and_no_execution(self):
        for bad in ("", " ", "a" * 2501):
            with self.subTest(bad=bad[:5]), self.assertRaises(ModelFailure):
                self.adapter.chat(bad, self.image)
        self.assertFalse(self.calls)

    def test_json_mode_explicit_only(self):
        self.adapter.chat("json", self.image, json_mode=True)
        self.assertEqual(self.calls[-1][1]["format"], "json")
        self.adapter.chat("обычный", self.image)
        self.assertNotIn("format", self.calls[-1][1])

    def test_no_remote_endpoint_allowed(self):
        with patch.dict(os.environ, {"PCVISION_OLLAMA_URL": "http://untrusted.example.com:11434"}):
            with self.assertRaises(ModelFailure):
                ModelConfig.from_environment()
        with patch.dict(os.environ, {"PCVISION_OLLAMA_URL": "http://127.0.0.1:11434"}):
            self.assertEqual(ModelConfig.from_environment().model, DEFAULT_MODEL)

    def test_invalid_ollama_body(self):
        def bad(_path, _payload, _timeout):
            return {"message": {"content": "  "}}
        with self.assertRaises(ModelFailure):
            OllamaAdapter(ModelConfig(), transport=bad).chat("test", self.image)

    def test_unavailable_transport(self):
        def unavailable(_path, _payload, _timeout):
            raise ConnectionRefusedError("connect refused")
        with self.assertRaises(ModelFailure) as ctx:
            OllamaAdapter(ModelConfig(), transport=unavailable).status()
        self.assertEqual(ctx.exception.code, "MODEL_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
