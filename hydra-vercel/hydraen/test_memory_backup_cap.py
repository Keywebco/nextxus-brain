"""Regression: Hydra memory backups are capped and storage-full saves keep the main bundle.

Jan 1, 2027. Commit Sentinel found memoryBackups from #80 was unbounded and
could fill sessionStorage, after which later saves silently stopped persisting.
Runs test_memory_backup_cap.js against the page's real inline script in Node.
"""
import shutil
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


@unittest.skipUnless(shutil.which("node"), "node is required for the browser-page harness")
class MemoryBackupCapTests(unittest.TestCase):
    def test_backups_capped_and_quota_handled(self):
        r = subprocess.run(["node", str(HERE / "test_memory_backup_cap.js"), str(HERE.parent.parent)],
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("7/7 passed", r.stdout, r.stdout)


if __name__ == "__main__":
    unittest.main()
