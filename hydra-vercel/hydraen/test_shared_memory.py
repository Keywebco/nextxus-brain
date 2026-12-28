"""Shared memory access switch tests. Roger teaching Dec 28, 2026."""
import unittest

from monolith import init_monolith, record_mind_entry, split_mind
from shared_memory import (
    can_read,
    context_block,
    live_feed,
    normalize_access,
    select_context,
)

ANCHOR = "a" * 64


def bundle_with_entries():
    bundle = init_monolith(ANCHOR)
    specs = [
        ({"role": "public", "unit_id": "visitor", "live_feed": True},
         "What is the dragon story?", "A public answer about dragons."),
        ({"role": "customer", "unit_id": "customer-1", "live_feed": True},
         "My order status?", "Customer one private-to-unit answer."),
        ({"role": "education", "unit_id": "education-1", "live_feed": True},
         "Lesson plan for fractions?", "Education answer."),
        ({"role": "federation", "unit_id": "nova", "live_feed": True},
         "Federation board state?", "Federation answer."),
        ({"role": "roger", "unit_id": "roger-main", "live_feed": True,
          "visibility": "private"},
         "Roger's private note?", "Owner only, authenticated."),
    ]
    for raw, q, a in specs:
        access = normalize_access(raw)
        bundle, _ = record_mind_entry(
            bundle, mind_id="hydra-source", question=q, proposal=a,
            provider="test", checkpoint_sha256=None, receipt_count=1,
            stop_reason="review_required", phases=["calculate"],
            access=access, expected_canon_sha256=ANCHOR)
    return bundle


class SharedMemoryTests(unittest.TestCase):
    def setUp(self):
        self.bundle = bundle_with_entries()

    def feed_questions(self, raw, authenticated=False):
        access = normalize_access(raw)
        access["authenticated"] = authenticated  # set by service after token verify
        out = live_feed(self.bundle, access)
        return [e["question"] for e in out["entries"]], out

    def test_public_sees_only_public(self):
        qs, _ = self.feed_questions({"role": "public", "unit_id": "visitor"})
        self.assertEqual(qs, ["What is the dragon story?"])

    def test_customer_sees_own_not_others(self):
        qs, _ = self.feed_questions({"role": "customer", "unit_id": "customer-1"},
                                    authenticated=True)
        self.assertIn("My order status?", qs)
        qs_anon, _ = self.feed_questions({"role": "customer", "unit_id": "customer-1"})
        self.assertNotIn("My order status?", qs_anon)
        qs2, _ = self.feed_questions({"role": "customer", "unit_id": "customer-2"})
        self.assertNotIn("My order status?", qs2)

    def test_education_and_federation_scopes(self):
        qs, _ = self.feed_questions({"role": "education", "unit_id": "education-1"})
        self.assertIn("Lesson plan for fractions?", qs)
        self.assertIn("Federation board state?", qs)
        self.assertNotIn("My order status?", qs)

    def test_private_owner_only_authenticated(self):
        for role in ("public", "customer", "education", "federation", "roger"):
            qs, _ = self.feed_questions({"role": role, "unit_id": "roger-main"})
            self.assertNotIn("Roger's private note?", qs, role)
        qs, _ = self.feed_questions({"role": "roger", "unit_id": "roger-main"},
                                    authenticated=True)
        self.assertIn("Roger's private note?", qs)

    def test_switch_off_feeds_nothing(self):
        out = live_feed(self.bundle, normalize_access(
            {"role": "roger", "unit_id": "roger-main", "live_feed": False}))
        self.assertEqual(out["switch"], "off")
        self.assertEqual(out["entries"], [])
        self.assertEqual(select_context(
            self.bundle,
            normalize_access({"role": "roger", "live_feed": False}),
            "dragon"), [])

    def test_write_visibility_capped_by_role(self):
        self.assertEqual(normalize_access(
            {"role": "public", "visibility": "federation"})["visibility"], "public")
        self.assertEqual(normalize_access(
            {"role": "customer"})["visibility"], "customer")
        self.assertEqual(normalize_access(
            {"role": "bogus"})["role"], "public")

    def test_recall_selects_relevant_permitted_memory(self):
        access = normalize_access({"role": "education", "unit_id": "education-1"})
        chosen = select_context(self.bundle, access, "fractions lesson")
        self.assertTrue(any("fractions" in e["question"] for e in chosen))
        self.assertTrue(all(can_read(e, access) for e in chosen))
        self.assertIn("SHARED MEMORY", context_block(chosen))

    def test_shard_entries_join_one_mind_feed(self):
        bundle, shard, _ = split_mind(self.bundle, label="Education Mind",
                                      expected_canon_sha256=ANCHOR)
        access = normalize_access({"role": "education", "unit_id": "education-1"})
        bundle, _ = record_mind_entry(
            bundle, mind_id=shard["shard_id"], question="Shard lesson?",
            proposal="From the shard.", provider="test", checkpoint_sha256=None,
            receipt_count=1, stop_reason="review_required", phases=["calculate"],
            access=access, expected_canon_sha256=ANCHOR)
        qs = [e["question"] for e in live_feed(bundle, access)["entries"]]
        self.assertIn("Shard lesson?", qs)
        # inherited copies deduplicated: dragon entry appears once
        self.assertEqual(qs.count("What is the dragon story?"), 1)

    def test_cursor_returns_only_new(self):
        access = normalize_access({"role": "federation", "unit_id": "nova"})
        first = live_feed(self.bundle, access, limit=2)
        self.assertEqual(first["count"], 2)
        rest = live_feed(self.bundle, access, since=first["next_cursor"])
        first_ids = {e["entry_id"] for e in first["entries"]}
        self.assertTrue(all(e["entry_id"] not in first_ids for e in rest["entries"]))


if __name__ == "__main__":
    unittest.main()
