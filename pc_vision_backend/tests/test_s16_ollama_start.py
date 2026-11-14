"""Deterministic checks for the one-click Windows Ollama launcher."""
from __future__ import annotations

import io
import json
import unittest
from unittest.mock import MagicMock, patch

from vision.ai import ollama_start


class HTTPResponse:
    status = 200

    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, _limit):
        return json.dumps(self.data).encode("utf-8")


class OllamaLauncherTests(unittest.TestCase):
    def test_running_server_reads_actual_tags(self):
        with patch.object(ollama_start.request, "urlopen", return_value=HTTPResponse({
            "models": [{"name": "qwen3-vl:2b-instruct"}, {"name": "other:latest"}]
        })):
            result = ollama_start.installed_models("http://127.0.0.1:11434")
        self.assertEqual(result, {"qwen3-vl:2b-instruct", "other:latest"})

    def test_invalid_response_does_not_claim_model_is_installed(self):
        with patch.object(ollama_start.request, "urlopen", return_value=HTTPResponse({"models": {}})):
            self.assertIsNone(ollama_start.installed_models("http://127.0.0.1:11434"))

    def test_does_not_launch_duplicate_server(self):
        with patch.object(ollama_start, "installed_models", return_value={"qwen3-vl:2b-instruct"}), \
             patch.object(ollama_start.subprocess, "Popen") as popen:
            self.assertEqual(ollama_start.ensure_running("ollama", "http://127.0.0.1:11434"),
                             {"qwen3-vl:2b-instruct"})
            popen.assert_not_called()

    def test_starts_server_if_api_is_unavailable(self):
        with patch.object(ollama_start, "installed_models", side_effect=[None, None, None, None, set()]), \
             patch.object(ollama_start.subprocess, "Popen") as popen, \
             patch.object(ollama_start.time, "sleep"):
            self.assertEqual(ollama_start.ensure_running("C:/Ollama/ollama.exe", "http://127.0.0.1:11434"), set())
            self.assertEqual(popen.call_args.args[0], ["C:/Ollama/ollama.exe", "serve"])

    def test_installed_model_is_not_downloaded_again(self):
        with patch.object(ollama_start, "find_ollama", return_value="ollama"), \
             patch.object(ollama_start, "ensure_running", return_value={"qwen3-vl:2b-instruct"}), \
             patch.object(ollama_start.subprocess, "run") as pull:
            self.assertEqual(ollama_start.run(), 0)
            pull.assert_not_called()

    def test_missing_model_is_downloaded_and_confirmed(self):
        with patch.object(ollama_start, "find_ollama", return_value="ollama"), \
             patch.object(ollama_start, "ensure_running", return_value=set()), \
             patch.object(ollama_start.subprocess, "run", return_value=MagicMock(returncode=0)) as pull, \
             patch.object(ollama_start, "installed_models", return_value={"qwen3-vl:2b-instruct"}):
            self.assertEqual(ollama_start.run(), 0)
            pull.assert_called_once_with(["ollama", "pull", "qwen3-vl:2b-instruct"], check=False)

    def test_missing_cli_is_reported_without_server_attempt(self):
        with patch.object(ollama_start, "find_ollama", return_value=None), \
             patch.object(ollama_start, "ensure_running") as server:
            self.assertEqual(ollama_start.run(), 1)
            server.assert_not_called()


if __name__ == "__main__":
    unittest.main()
