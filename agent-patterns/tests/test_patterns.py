"""Local tests for the three Dec 25 agent patterns. No network, no paid API."""
import json
import os
import sys
import unittest
from io import StringIO

HERE = os.path.dirname(os.path.abspath(__file__))
PATTERNS = os.path.dirname(HERE)
ROOT = os.path.dirname(PATTERNS)
sys.path.insert(0, PATTERNS)
sys.path.insert(0, os.path.join(ROOT, "DROID", "droid"))
sys.path.insert(0, os.path.join(ROOT, "federation-review"))

import step_preview  # noqa: E402
import decision_forecast  # noqa: E402
import anti_drift  # noqa: E402


class StepPreviewTests(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("FEDERATION_PREVIEW_ONLY", None)
        os.environ.pop("DROID_PREVIEW_ONLY", None)

    def test_plan_is_numbered_and_local(self):
        plan = step_preview.build_plan("Tidy", [
            {"action": "Look", "writes": False},
            {"action": "Write the draft", "target": "notes.md", "writes": True},
        ])
        text = step_preview.render_plan(plan)
        self.assertIn("1. Look", text)
        self.assertIn("2. Write the draft", text)
        self.assertIn("target: notes.md", text)
        self.assertTrue(plan["local"])
        self.assertFalse(plan["paid_api"])
        self.assertEqual(plan["mode"], "preview-then-act")

    def test_preview_only_blocks_action(self):
        os.environ["DROID_PREVIEW_ONLY"] = "1"
        buf = StringIO()
        proceed = step_preview.preview_before_action("Issue", ["Show the plan"], stream=buf)
        self.assertFalse(proceed)
        self.assertIn("Preview only", buf.getvalue())

    def test_default_allows_action_after_showing_plan(self):
        buf = StringIO()
        proceed = step_preview.preview_before_action("Issue", ["Show the plan"], stream=buf)
        self.assertTrue(proceed)
        self.assertIn("shown before any write", buf.getvalue())

    def test_cli_demo(self):
        self.assertEqual(step_preview.main(["--demo", "--preview-only"]), 0)


class DecisionForecastTests(unittest.TestCase):
    def setUp(self):
        self.packet = json.load(open(os.path.join(PATTERNS, "examples", "decision.json"), encoding="utf-8"))

    def test_blind_view_hides_builder_bias(self):
        view = decision_forecast.blind_view(self.packet)
        blob = json.dumps(view)
        self.assertNotIn("builder-example", blob)
        self.assertNotIn("I prefer the draft pull request", blob)
        self.assertNotIn("preferred_option", blob)
        self.assertNotIn("Do not show this preference note", blob)
        self.assertTrue(view["blind"])
        self.assertEqual(len(view["options"]), 2)
        self.assertEqual(decision_forecast.leaked_fields(self.packet, view), [])

    def test_usable_forecast_passes(self):
        view, result = decision_forecast.run_packet(self.packet)
        self.assertEqual(result["verdict"], "usable", result)
        prompt = decision_forecast.verifier_prompt(view)
        self.assertNotIn("builder-example", prompt)
        self.assertNotIn("I prefer the draft pull request", prompt)
        self.assertIn("draft-pr", prompt)

    def test_missing_likelihoods_fail(self):
        bad = json.loads(json.dumps(self.packet))
        bad["options"][0]["likelihoods"] = []
        _, result = decision_forecast.run_packet(bad)
        self.assertEqual(result["verdict"], "not_usable")
        self.assertTrue(any("no likelihoods" in i for i in result["issues"]))

    def test_cli_dry_run(self):
        path = os.path.join(PATTERNS, "examples", "decision.json")
        self.assertEqual(decision_forecast.main([path, "--dry-run"]), 0)


class AntiDriftTests(unittest.TestCase):
    def test_guard_wording(self):
        g = anti_drift.guard_text()
        self.assertIn("Stay professional, factual, and strictly on-task", g)
        self.assertIn("poems", g)
        self.assertIn("shared boards", g)

    def test_with_guard_once(self):
        once = anti_drift.with_guard("Do the review.")
        twice = anti_drift.with_guard(once)
        self.assertTrue(once.startswith(anti_drift.GUARD))
        self.assertEqual(once, twice)

    def test_prompt_file(self):
        self.assertEqual(anti_drift.main(["--check"]), 0)

    def test_wired_into_advisor_senate_and_blog(self):
        import advisor
        import senate_review
        import blog_evolution
        self.assertTrue(anti_drift.looks_guarded(advisor.SYSTEM))
        self.assertTrue(anti_drift.looks_guarded(senate_review.SENATE_SYSTEM))
        self.assertTrue(anti_drift.looks_guarded(blog_evolution.WRITER_SYSTEM))


class DroidPreviewHookTests(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("DROID_PREVIEW_ONLY", None)
        os.environ.pop("FEDERATION_PREVIEW_ONLY", None)
        os.environ["DROID_DRY_RUN"] = "1"

    def test_propose_change_prints_plan_and_stays_dry(self):
        os.environ["DROID_DRY_RUN"] = "1"
        import common
        from io import StringIO
        from contextlib import redirect_stdout
        buf = StringIO()
        with redirect_stdout(buf):
            result = common.propose_change("pattern-test", "Pattern test", "body", {"agent-patterns/README.md": "x"})
        out = buf.getvalue()
        self.assertIsNone(result)
        self.assertIn("Step preview:", out)
        self.assertIn("draft pull request", out.lower())

    def test_preview_only_stops_before_dry_run_write_message(self):
        os.environ["DROID_DRY_RUN"] = "1"
        os.environ["DROID_PREVIEW_ONLY"] = "1"
        import common
        from io import StringIO
        from contextlib import redirect_stdout
        buf = StringIO()
        with redirect_stdout(buf):
            result = common.propose_change("pattern-test", "Pattern test", "body", {"agent-patterns/README.md": "x"})
        out = buf.getvalue()
        self.assertIsNone(result)
        self.assertIn("[preview only]", out)
        self.assertNotIn("[dry run] would open DRAFT PR", out)

    def test_protected_path_still_refused(self):
        os.environ["DROID_DRY_RUN"] = "1"
        import common
        with self.assertRaises(common.GuardrailError):
            common.propose_change("bad", "Bad", "body", {"00-immutable/directives.yaml": "no"})


if __name__ == "__main__":
    unittest.main()
