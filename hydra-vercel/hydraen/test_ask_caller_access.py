"""Regression: POST /ask must resolve identity like every other route.

Jan 1, 2027. Commit Sentinel found that ask() used normalize_access plus
_durable_identity, so a token-less caller claiming shared_memory.role="roger"
received federation, education and customer entries in mind_bundle and
recalled_entry_ids. ask() now uses _caller_access: no verified token means
public. Offline, synthetic data, model call stubbed.
"""
import copy
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

os.environ["HYDRA_MEMORY_DIR"] = tempfile.mkdtemp(prefix="hydra-ask-access-")

import service  # noqa: E402
import monolith  # noqa: E402
import test_bundle_visibility as fx  # noqa: E402

HERE = Path(__file__).resolve().parent
EDU = "EDU-ONLY-QUESTION"
CUST = "CUST-ONLY-QUESTION"
NON_PUBLIC = {fx.FED, fx.PRIV, fx.SHARD_FED, EDU, CUST}


class _R:
    pass


def _stub_executive(question, **kw):
    r = _R()
    r.stop_reason = "test"
    r.proposal = "stub answer"
    r.phases = []
    r.journal = _R()
    r.journal.entries = []
    meta = {"free_only": True, "model": None, "actual_model": None, "cost_usd": 0,
            "max_price_usd_per_million": {"prompt": 0, "completion": 0}}
    return r, "stub", False, False, None, meta


def planted():
    b = fx.planted_bundle()
    for vis, role, unit, q in (("education", "education", "edu-1", EDU),
                               ("customer", "customer", "cust-1", CUST)):
        b, _ = monolith.record_mind_entry(
            b, mind_id=b["source"]["mind_id"], question=q, proposal="answer to " + q,
            provider="test", checkpoint_sha256=None, receipt_count=0, stop_reason="x",
            phases=[], access={"role": role, "unit_id": unit, "visibility": vis, "authenticated": True},
            expected_canon_sha256=service.ANCHOR)
    return b


def load_adapter():
    spec = importlib.util.spec_from_file_location("vercel_adapter_ask", HERE.parent / "api" / "index.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class AskCallerAccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = load_adapter()

    def setUp(self):
        # ask() saves server state; keep it inside this test's own temp dir so
        # other test modules sharing the process are not affected.
        self._state = service.MONOLITH_STATE
        service.MONOLITH_STATE = Path(tempfile.mkdtemp(prefix="hydra-ask-state-")) / "monolith_state.json"
        self.bundle = planted()
        self.by_id = {}
        for e in self.bundle["source"]["entries"]:
            self.by_id[e["entry_id"]] = e["question"]
        for s in self.bundle["shards"].values():
            for e in s.get("inherited_entries", []) + s.get("local_entries", []):
                self.by_id[e["entry_id"]] = e["question"]
        self._exec = service._run_executive
        self._mem = service._memory_call
        service._run_executive = _stub_executive
        service._memory_call = fx.fake_memory({"tok-roger": ("roger", "roger-main"),
                                               "tok-fed": ("federation", "nova")})

    def tearDown(self):
        service.MONOLITH_STATE = self._state
        service._run_executive = self._exec
        service._memory_call = self._mem

    def ask(self, shared_memory, local=False, bearer=None, bundle=True, question="what do you remember"):
        cls = service.H if local else self.adapter.handler
        h = cls.__new__(cls)
        h.path = "/ask"
        h.headers = {"Authorization": "Bearer " + bearer} if bearer else {}
        body = {"question": question, "shared_memory": shared_memory}
        if bundle:
            body["mind_bundle"] = copy.deepcopy(self.bundle)
        h._read_json = lambda: copy.deepcopy(body)
        res = []
        h._send = lambda c, o: res.append((c, o))
        h.do_POST()
        return res[0]

    def recalled_questions(self, out):
        return {self.by_id.get(i, "<new>") for i in out["shared_memory"].get("recalled_entry_ids", [])}

    def assert_public_only(self, code, out):
        self.assertEqual(code, 200, out)
        bq = set(fx.bundle_questions(out["mind_bundle"]))
        self.assertIn(fx.PUB, bq)
        self.assertFalse(bq & NON_PUBLIC, bq)
        rq = self.recalled_questions(out)
        self.assertFalse(rq & NON_PUBLIC, rq)
        self.assertEqual(out["shared_memory"]["role"], "public")
        self.assertFalse(out["shared_memory"]["authenticated"])

    def test_tokenless_claimed_roles_get_public_only(self):
        claims = [
            {"role": "roger", "unit_id": "roger-main", "live_feed": True},
            {"role": "roger", "unit_id": "roger-main", "visibility": "private", "live_feed": True},
            {"role": "federation", "unit_id": "nova", "live_feed": True},
            {"role": "education", "unit_id": "edu-1", "live_feed": True},
            {"role": "customer", "unit_id": "cust-1", "live_feed": True},
            {"role": "roger", "unit_id": "roger-main", "auth_token": "invalid", "live_feed": True},
        ]
        for sm in claims:
            for local in (False, True):
                with self.subTest(claim=sm, local=local):
                    self.assert_public_only(*self.ask(sm, local=local))

    def test_tokenless_spoof_without_bundle_reads_server_state_public_only(self):
        service.save_bundle(service.MONOLITH_STATE, copy.deepcopy(self.bundle))
        for local in (False, True):
            with self.subTest(local=local):
                self.assert_public_only(*self.ask(
                    {"role": "roger", "unit_id": "roger-main", "live_feed": True}, local=local, bundle=False))

    def test_tokenless_spoof_writes_public_entry(self):
        code, out = self.ask({"role": "roger", "unit_id": "roger-main", "visibility": "federation"})
        self.assertEqual(code, 200, out)
        self.assertEqual(out["shared_memory"]["visibility_written"], "public")

    def test_authenticated_owner_still_gets_own_entries(self):
        for local in (False, True):
            with self.subTest(local=local):
                code, out = self.ask({"role": "roger", "unit_id": "roger-main", "live_feed": True,
                                      "auth_token": "tok-roger"}, local=local,
                                      question="PRIVATE-QUESTION")
                self.assertEqual(code, 200, out)
                bq = set(fx.bundle_questions(out["mind_bundle"]))
                self.assertTrue({fx.PUB, fx.PRIV, fx.FED, fx.SHARD_FED, EDU, CUST} <= bq, bq)
                self.assertIn(fx.PRIV, self.recalled_questions(out))
                self.assertTrue(out["shared_memory"]["authenticated"])
                self.assertEqual(out["shared_memory"]["role"], "roger")

    def test_authenticated_federation_unit_gets_federation_not_private(self):
        code, out = self.ask({"role": "federation", "unit_id": "nova", "live_feed": True,
                              "auth_token": "tok-fed"})
        self.assertEqual(code, 200, out)
        bq = set(fx.bundle_questions(out["mind_bundle"]))
        self.assertIn(fx.FED, bq)
        self.assertNotIn(fx.PRIV, bq)

    def test_other_routes_tokenless_spoof_public_only(self):
        for route in ("split", "merge", "shards", "feed"):
            for local in (False, True):
                cls = service.H if local else self.adapter.handler
                h = cls.__new__(cls)
                h.path = "/" + route
                h.headers = {}
                body = {"mind_bundle": copy.deepcopy(self.bundle),
                        "shared_memory": {"role": "roger", "unit_id": "roger-main", "live_feed": True}}
                if route == "merge":
                    body["shard_id"] = "all"
                h._read_json = lambda b=body: copy.deepcopy(b)
                res = []
                h._send = lambda c, o: res.append((c, o))
                h.do_POST()
                code, out = res[0]
                with self.subTest(route=route, local=local):
                    self.assertEqual(code, 200, out)
                    bq = set(fx.bundle_questions(out["mind_bundle"]))
                    self.assertFalse(bq & NON_PUBLIC, (route, bq))
                    if route == "feed":
                        fq = {e.get("question") for e in out.get("entries", [])}
                        self.assertFalse(fq & NON_PUBLIC, fq)


if __name__ == "__main__":
    unittest.main()
