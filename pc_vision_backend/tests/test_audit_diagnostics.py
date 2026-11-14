"""Audit must preserve the names/tracebacks of failing Windows tests."""
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
import tempfile
import unittest
from unittest.mock import patch

from vision import audit


class Completed:
    def __init__(self, status: int, stdout: str, stderr: str):
        self.returncode = status
        self.stdout = stdout
        self.stderr = stderr


class AuditDiagnosticsTests(unittest.TestCase):
    def test_failed_unittest_keeps_full_traceback_and_test_names(self):
        with tempfile.TemporaryDirectory() as folder:
            location = Path(folder) / 'failures.log'
            sample = ('Ran 431 tests in 26.025s\nFAILED (failures=7, errors=15)\n'
                      'FAIL: test_bad (test_module.Tests.test_bad)\n'
                      'ERROR: test_crash (test_module.Tests.test_crash)\n'
                      'Traceback (most recent call last):\nValueError: deliberate test failure\n')
            with patch.object(audit, 'UNITTEST_LOG', location), patch.object(audit.subprocess, 'run',
                        return_value=Completed(1, '', sample)):
                scan = audit.Audit(False, False)
                with redirect_stdout(StringIO()):
                    self.assertFalse(scan.command('Python unittest', ['python', '-m', 'unittest']))
                self.assertEqual(scan.results[0]['status'], 'FAIL')
                self.assertIn('test_bad', scan.results[0]['detail'])
                self.assertIn('test_crash', scan.results[0]['detail'])
                self.assertIn(location.name, scan.results[0]['detail'])
                self.assertIn('ValueError: deliberate test failure', location.read_text('utf-8'))

    def test_success_discards_stale_failure_log(self):
        with tempfile.TemporaryDirectory() as folder:
            location = Path(folder) / 'failures.log'
            location.write_text('stale failure')
            with patch.object(audit, 'UNITTEST_LOG', location), patch.object(audit.subprocess, 'run',
                        return_value=Completed(0, '', 'Ran 431 tests in 5s\nOK (skipped=48)')):
                scan = audit.Audit(False, False)
                with redirect_stdout(StringIO()):
                    self.assertTrue(scan.command('Python unittest', ['python', '-m', 'unittest']))
                self.assertEqual(scan.results[0]['status'], 'PASS')
                self.assertIn('skipped=48', scan.results[0]['detail'])
                self.assertFalse(location.exists())

    def test_windows_nul_interleaving_is_normalized_in_summary(self):
        with patch.object(audit.subprocess, 'run', return_value=Completed(0, '',
                                                                        'P\x00A\x00S\x00S\x00 ai_model')):
            scan = audit.Audit(False, False)
            with redirect_stdout(StringIO()):
                self.assertTrue(scan.command('Real ONNX inference', ['python', '-m', 'vision.neural.smoke']))
            self.assertIn('PASS ai_model', scan.results[0]['detail'])
            self.assertNotIn('\x00', scan.results[0]['detail'])


if __name__ == '__main__':
    unittest.main()
