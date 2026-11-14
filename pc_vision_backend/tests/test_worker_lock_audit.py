"""Process-level lock tests run without Django and without a real queue."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from vision.worker_lock import WorkerAlreadyRunning, single_batch_worker


class BatchWorkerLockTests(unittest.TestCase):
    def test_second_lock_rejected_until_first_released(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'worker.lock'
            with single_batch_worker(path):
                with self.assertRaises(WorkerAlreadyRunning):
                    with single_batch_worker(path):
                        self.fail('Second worker should not enter')
            with single_batch_worker(path):
                self.assertTrue(path.is_file())

    def test_lock_released_on_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'worker.lock'
            with self.assertRaisesRegex(RuntimeError, 'simulate'):
                with single_batch_worker(path):
                    raise RuntimeError('simulate worker error')
            with single_batch_worker(path):
                pass

    def test_other_process_cannot_start(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'worker.lock'
            script = """
import sys
from pathlib import Path
from vision.worker_lock import single_batch_worker, WorkerAlreadyRunning
try:
    with single_batch_worker(Path(sys.argv[1])):
        print("WRONG")
except WorkerAlreadyRunning:
    print("LOCKED")
"""
            with single_batch_worker(path):
                result = subprocess.run([sys.executable, '-c', script, str(path)],
                    capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), 'LOCKED')


if __name__ == '__main__':
    unittest.main()
