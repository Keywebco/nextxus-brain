import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from offline_integration import manifest_anchor, run_offline_integration

NOW = datetime(2026, 12, 25, tzinfo=timezone.utc)
ANCHOR = manifest_anchor(b"pinned-manifest-fixture")


class OfflineIntegrationTest(unittest.TestCase):
    def test_full_offline_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.chmod(tmp, 0o700)
            r = run_offline_integration(
                "What remains unverified?", checkpoint_dir=Path(tmp),
                canon_sha256=ANCHOR, clock=lambda: NOW)
            self.assertEqual(r.stop_reason, "review_required")
            self.assertEqual(r.phases, ("calculate", "recalculate", "variation"))
            self.assertEqual(r.receipts, 3)
            self.assertEqual(r.restored_receipts, 3)
            self.assertEqual(len(r.checkpoint_sha256), 64)
            self.assertFalse(r.execution_allowed)
            files = list(Path(tmp).glob("*.json"))
            self.assertEqual(len(files), 1)
            self.assertEqual(oct(files[0].stat().st_mode & 0o777), "0o600")

    def test_anchor_is_sha256(self):
        self.assertEqual(len(ANCHOR), 64)


if __name__ == "__main__":
    unittest.main()
