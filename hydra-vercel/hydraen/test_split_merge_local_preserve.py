"""Regression: split and merge must not shrink the owner's saved browser bundle.

Jan 1, 2027. Commit Sentinel found that after nextxus-brain #78 the Vercel
handler returns only the caller's visibility view for /split and /merge, and
the Hydra page replaced its saved sessionStorage bundle with that view,
dropping private and Federation-only entries. The page now merges the returned
view into the saved bundle, reseals it, and backs up the previous bundle.

Runs the page's real inline script in Node with a simulated DOM and sends the
captured requests to the real Vercel handler, offline with synthetic data.
"""
import shutil
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


@unittest.skipUnless(shutil.which("node"), "node is required for the browser-page harness")
class SplitMergeLocalPreserveTests(unittest.TestCase):
    def test_browser_page_keeps_owner_entries(self):
        r = subprocess.run(
            ["node", str(HERE / "test_split_merge_browser.js"), str(ROOT)],
            capture_output=True, text=True, timeout=300,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("20/20 passed", r.stdout, r.stdout)


if __name__ == "__main__":
    unittest.main()
