"""Regression tests: mind_bundle returned by /feed, POST /feed and /shards
must carry only what the caller may read, and a caller without a valid
enrolled token is role public whatever role it claims.

Chief of Staff live evaluation, Dec 28, 2026. Planted-entry cases."""
import json
import os
import tempfile
import unittest

_TMP = tempfile.mkdtemp(prefix="hydra-bundle-vis-")
os.environ["HYDRA_MEMORY_DIR"] = _TMP

import service  # noqa: E402
import monolith  # noqa: E402
from monolith import record_mind_entry, split_mind, verify_bundle, load_or_init_bundle  # noqa: E402

FED = "FED-ONLY-QUESTION"
PRIV = "PRIVATE-QUESTION"
PUB = "PUBLIC-QUESTION"
SHARD_FED = "SHARD-FED-ONLY-QUESTION"


def planted_bundle():
    b = load_or_init_bundle(service.MONOLITH_STATE, service.ANCHOR)
    specs = [
        (b["source"]["mind_id"], {"role": "federation", "unit_id": "nova", "visibility": "federation", "authenticated": True}, FED),
        (b["source"]["mind_id"], {"role": "roger", "unit_id": "roger-main", "visibility": "private", "authenticated": True}, PRIV),
        (b["source"]["mind_id"], {"role": "public", "unit_id": "visitor", "visibility": "public", "authenticated": False}, PUB),
    ]
    for mind, access, q in specs:
        b, _ = record_mind_entry(b, mind_id=mind, question=q, proposal="answer to " + q,
                                 provider="test", checkpoint_sha256=None, receipt_count=0,
                                 stop_reason="x", phases=[], access=access,
                                 expected_canon_sha256=service.ANCHOR)
    b, summary, _ = split_mind(b, label="planted shard", expected_canon_sha256=service.ANCHOR)
    sid = summary["shard_id"]
    b, _ = record_mind_entry(b, mind_id=sid, question=SHARD_FED, proposal="shard federation answer",
                             provider="test", checkpoint_sha256=None, receipt_count=0,
                             stop_reason="x", phases=[], access={"role": "federation", "unit_id": "nova", "visibility": "federation", "authenticated": True},
                             expected_canon_sha256=service.ANCHOR)
    return b


def fake_memory(tokens):
    """Stand-in for the durable memory service: tokens map to (role, unit_id)."""
    def _call(action, body=None, token=None, timeout=12):
        if token and token in tokens:
            role, unit = tokens[token]
            return 200, {"ok": True, "authenticated": True, "role": role,
                         "unit_id": unit, "entries": []}
        if token:
            return 401, {"ok": False, "error": "invalid unit token"}
        return 200, {"ok": True, "authenticated": False, "role": "public",
                     "unit_id": "anonymous", "entries": []}
    return _call


def bundle_questions(bundle):
    qs = [e.get("question") for e in bundle["source"]["entries"]]
    for s in bundle["shards"].values():
        qs += [e.get("question") for e in s.get("inherited_entries", [])]
        qs += [e.get("question") for e in s.get("local_entries", [])]
    return qs


class BundleVisibilityTests(unittest.TestCase):
    def setUp(self):
        self.bundle = planted_bundle()
        self._orig = service._memory_call
        service._memory_call = fake_memory({"tok-fed": ("federation", "nova"),
                                            "tok-roger": ("roger", "roger-main")})

    def tearDown(self):
        service._memory_call = self._orig

    def assert_public_view(self, bundle):
        qs = bundle_questions(bundle)
        self.assertIn(PUB, qs)
        self.assertNotIn(FED, qs)
        self.assertNotIn(PRIV, qs)
        self.assertNotIn(SHARD_FED, qs)
        verify_bundle(bundle, expected_canon_sha256=service.ANCHOR)

    # 1) mind_bundle filtered with the feed's visibility rules
    def test_feed_bundle_public_only_for_anonymous(self):
        out = service.feed_payload(mind_bundle=self.bundle, access_raw={"role": "public"})
        self.assert_public_view(out["mind_bundle"])
        self.assertEqual(out["bundle_hash"], out["mind_bundle"]["bundle_hash"])

    def test_shards_bundle_public_only_for_anonymous(self):
        out = service.shards_status(mind_bundle=self.bundle)
        self.assert_public_view(out["mind_bundle"])
        self.assertEqual(out["bundle_hash"], out["mind_bundle"]["bundle_hash"])

    def test_server_disk_bundle_filtered_on_get_feed_and_shards(self):
        monolith.save_bundle(service.MONOLITH_STATE, self.bundle)
        try:
            self.assert_public_view(service.feed_payload()["mind_bundle"])
            self.assert_public_view(service.shards_status()["mind_bundle"])
        finally:
            if service.MONOLITH_STATE.exists():
                service.MONOLITH_STATE.unlink()

    # 2) no valid token => public, whatever role is claimed
    def test_claimed_roger_without_token_is_public_in_feed(self):
        out = service.feed_payload(mind_bundle=self.bundle,
                                   access_raw={"role": "roger", "unit_id": "roger-main"})
        self.assertEqual(out["role"], "public")
        self.assertFalse(out["authenticated"])
        self.assertEqual([e["question"] for e in out["entries"]], [PUB])
        self.assert_public_view(out["mind_bundle"])

    def test_claimed_federation_without_token_is_public_in_shards(self):
        out = service.shards_status(mind_bundle=self.bundle,
                                    access_raw={"role": "federation", "unit_id": "nova"})
        self.assert_public_view(out["mind_bundle"])

    def test_invalid_token_with_claimed_roger_is_public(self):
        out = service.feed_payload(mind_bundle=self.bundle,
                                   access_raw={"role": "roger", "unit_id": "roger-main"},
                                   auth_token="tok-bogus")
        self.assertEqual(out["role"], "public")
        self.assertEqual([e["question"] for e in out["entries"]], [PUB])
        self.assert_public_view(out["mind_bundle"])

    # enrolled callers keep what their verified role may read
    def test_enrolled_federation_keeps_federation_entries(self):
        out = service.feed_payload(mind_bundle=self.bundle, access_raw={"role": "public"},
                                   auth_token="tok-fed")
        qs = bundle_questions(out["mind_bundle"])
        self.assertEqual(out["role"], "federation")
        self.assertIn(FED, qs)
        self.assertIn(SHARD_FED, qs)
        self.assertIn(PUB, qs)
        self.assertNotIn(PRIV, qs)
        verify_bundle(out["mind_bundle"], expected_canon_sha256=service.ANCHOR)

    def test_enrolled_roger_owner_keeps_private_entry(self):
        out = service.shards_status(mind_bundle=self.bundle, auth_token="tok-roger")
        qs = bundle_questions(out["mind_bundle"])
        self.assertIn(PRIV, qs)
        self.assertIn(FED, qs)
        verify_bundle(out["mind_bundle"], expected_canon_sha256=service.ANCHOR)

    def test_filtered_bundle_round_trips_through_ask_loader(self):
        out = service.feed_payload(mind_bundle=self.bundle)
        again = load_or_init_bundle(service.MONOLITH_STATE, service.ANCHOR,
                                    incoming_bundle=json.loads(json.dumps(out["mind_bundle"])))
        self.assertEqual(again["bundle_hash"], out["mind_bundle"]["bundle_hash"])


if __name__ == "__main__":
    unittest.main()
