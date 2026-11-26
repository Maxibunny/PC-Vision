"""Runs without Django or an Android SDK; uses the real registry/executor."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from s22_services import django_ready, ensure, worker_status
from vision.core.executor import execute
from vision.core.image_io import InvalidImage, read_image
from vision.core.registry import REGISTRY
from vision.pipeline_plan import normalize_plan
from vision.worker_heartbeat import heartbeat_is_fresh, worker_heartbeat
from vision.worker_lock import WorkerAlreadyRunning


class S22S23LogicTests(unittest.TestCase):
    def test_health_requires_s23_protocol(self):
        with patch("s22_services.json_get", return_value={"status": "ok"}):
            self.assertFalse(django_ready())
        with patch("s22_services.json_get", return_value={"status": "ok", "pipeline_protocol": 2, "mcp_pipeline": True}):
            self.assertTrue(django_ready())

    def test_occupied_port_does_not_spawn(self):
        with patch("s22_services.tcp_open", return_value=True), patch("s22_services.wait_ready", return_value=False), patch("s22_services.spawn") as spawn:
            self.assertEqual(ensure(lambda: False, 8765, ["unused"], True), "PORT_OCCUPIED_NOT_READY")
            spawn.assert_not_called()

    def test_status_never_starts_service(self):
        with patch("s22_services.tcp_open", return_value=False), patch("s22_services.spawn") as spawn:
            self.assertEqual(ensure(lambda: False, 8765, ["unused"], False), "STOPPED")
            spawn.assert_not_called()

    def test_ready_service_is_reused(self):
        with patch("s22_services.spawn") as spawn:
            self.assertEqual(ensure(lambda: True, 8765, ["unused"], True), "READY")
            spawn.assert_not_called()

    def test_worker_requires_fresh_heartbeat(self):
        with patch("s22_services.single_batch_worker", side_effect=WorkerAlreadyRunning), patch("s22_services.heartbeat_is_fresh", return_value=False):
            self.assertEqual(worker_status(), "LOCKED_WITHOUT_S23_HEARTBEAT")
        with patch("s22_services.single_batch_worker", side_effect=WorkerAlreadyRunning), patch("s22_services.heartbeat_is_fresh", return_value=True):
            self.assertEqual(worker_status(), "READY")

    def test_heartbeat_written_and_cleaned(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "worker.json"
            self.assertFalse(heartbeat_is_fresh(path))
            with worker_heartbeat(path):
                self.assertTrue(heartbeat_is_fresh(path))
            self.assertFalse(path.exists())

    def test_old_invalid_and_future_heartbeat_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "worker.json"
            for data in ({"protocol": 1, "pid": 2, "time": 100},
                         {"protocol": 2, "pid": 2, "time": 80},
                         {"protocol": 2, "pid": 2, "time": 101},
                         {"protocol": 2, "pid": 0, "time": 100}):
                path.write_text(json.dumps(data))
                self.assertFalse(heartbeat_is_fresh(path, now=100))

    def test_normalization_uses_real_schema(self):
        result = normalize_plan([{"method_id": "gamma_correction", "parameters": {"gamma": 1.4}}])
        self.assertEqual(result[0]["parameters"]["gamma"], 1.4)
        self.assertEqual(result[0]["parameters"]["gamma_gain"], 1)

    def test_invalid_plans(self):
        pair = next(key for key, spec in REGISTRY.items() if "REFERENCE_IMAGE" in spec.input_types)
        for steps in ([], [{}] * 9, [{"method_id": "fake"}], [{"method_id": pair}],
                      [{"method_id": "gamma_correction", "parameters": {"gamma": -999}}],
                      [{"method_id": "flip_horizontal", "parameters": []}],
                      [{"method_id": "flip_horizontal", "tool": "fake"}]):
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                normalize_plan(steps)

    def test_two_real_cv_steps(self):
        image = Image.new("RGB", (12, 12), (0, 0, 0))
        image.putpixel((0, 0), (255, 20, 30))
        plan = normalize_plan([{"method_id": "flip_horizontal"}, {"method_id": "flip_vertical"}])
        result = image
        for step in plan:
            result = execute(result, step["method_id"], step["parameters"])
        self.assertEqual(result.getpixel((11, 11)), (255, 20, 30))
        self.assertEqual(image.getpixel((0, 0)), (255, 20, 30))
        self.assertEqual(image.getpixel((11, 11)), (0, 0, 0))

    def test_internal_reader_has_explicit_separate_limit(self):
        buffer = io.BytesIO()
        Image.new("RGB", (12, 12)).save(buffer, "PNG")
        raw = buffer.getvalue()
        buffer.size = len(raw)
        buffer.seek(0)
        with self.assertRaises(InvalidImage):
            read_image(buffer, max_bytes=len(raw) - 1)
        buffer.seek(0)
        self.assertEqual(read_image(buffer, max_bytes=len(raw)).size, (12, 12))
