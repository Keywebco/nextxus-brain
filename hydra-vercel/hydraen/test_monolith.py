"""Comprehensive unit & HTTP API tests for Hydra Monolith Split/Rejoin & Local Core."""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

HYDRAEN_DIR = Path(__file__).resolve().parent
HYDRA_VERCEL_DIR = HYDRAEN_DIR.parent
if str(HYDRAEN_DIR) not in sys.path:
    sys.path.insert(0, str(HYDRAEN_DIR))

from local_core import LocalCoreProvider
from monolith import (
    MONOLITH_SOURCE_ID,
    MonolithError,
    MonolithTamperError,
    init_monolith,
    list_shards,
    merge_shards,
    record_mind_entry,
    split_mind,
    verify_bundle,
)
from offline_integration import manifest_anchor

CANON = manifest_anchor((HYDRA_VERCEL_DIR / "SOURCE_MANIFEST.json").read_bytes())


class MonolithEngineTests(unittest.TestCase):
    def test_init_and_verify(self):
        b = init_monolith(CANON)
        self.assertEqual(verify_bundle(b, expected_canon_sha256=CANON), b)
        self.assertIs(b["execution_allowed"], False)
        self.assertEqual(b["source"]["mind_id"], MONOLITH_SOURCE_ID)
        self.assertEqual(b["shards"], {})

    def test_split_multiple_independent_minds_and_merge_with_provenance(self):
        b = init_monolith(CANON)
        # Seed one entry on source before splitting
        b, seed = record_mind_entry(
            b,
            mind_id=MONOLITH_SOURCE_ID,
            question="Initial source question",
            proposal="Source baseline proposal",
            provider="hydra-local-core",
            checkpoint_sha256="a" * 64,
            receipt_count=3,
            stop_reason="review_required",
            phases=["calculate", "recalculate", "variation"],
            expected_canon_sha256=CANON,
        )

        # Split two independent full minds from source
        b, s1, r1 = split_mind(b, label="Mind Alpha", purpose="Research", expected_canon_sha256=CANON)
        b, s2, r2 = split_mind(b, label="Mind Beta", purpose="Verification", expected_canon_sha256=CANON)
        self.assertNotEqual(s1["shard_id"], s2["shard_id"])
        self.assertEqual(s1["inherited_count"], 1)
        self.assertEqual(s2["inherited_count"], 1)
        self.assertEqual(r1["origin_hash"], b["source"]["state_hash"])
        self.assertEqual(r2["origin_hash"], b["source"]["state_hash"])

        # Each shard records independent entries
        b, e1 = record_mind_entry(
            b,
            mind_id=s1["shard_id"],
            question="Alpha independent question",
            proposal="Alpha independent proposal",
            provider="hydra-local-core",
            checkpoint_sha256="b" * 64,
            receipt_count=3,
            stop_reason="review_required",
            phases=["calculate", "recalculate", "variation"],
            expected_canon_sha256=CANON,
        )
        b, e2 = record_mind_entry(
            b,
            mind_id=s2["shard_id"],
            question="Beta independent question",
            proposal="Beta independent proposal",
            provider="hydra-local-core",
            checkpoint_sha256="c" * 64,
            receipt_count=3,
            stop_reason="review_required",
            phases=["calculate", "recalculate", "variation"],
            expected_canon_sha256=CANON,
        )
        # Also add a duplicate content entry on s2 to test deduplication on merge
        b, _ = record_mind_entry(
            b,
            mind_id=s2["shard_id"],
            question="Alpha independent question",
            proposal="Alpha independent proposal",
            provider="hydra-local-core",
            checkpoint_sha256="b" * 64,
            receipt_count=3,
            stop_reason="review_required",
            phases=["calculate", "recalculate", "variation"],
            expected_canon_sha256=CANON,
        )

        # Source still has only 1 entry until merge
        self.assertEqual(len(b["source"]["entries"]), 1)
        summary = list_shards(b, expected_canon_sha256=CANON)
        self.assertEqual(summary["active_shards"], 2)

        # Merge all shards back into One Mind Source
        b, receipt = merge_shards(b, shard_id="all", expected_canon_sha256=CANON)
        self.assertEqual(receipt["entries_added"], 2)
        self.assertEqual(receipt["entries_deduplicated"], 1)
        self.assertEqual(len(b["source"]["entries"]), 3)
        self.assertEqual(len(b["source"]["merges"]), 1)
        self.assertEqual(list_shards(b, expected_canon_sha256=CANON)["active_shards"], 0)

        # Verify provenance on merged entries
        by_id = {e["entry_id"]: e for e in b["source"]["entries"]}
        self.assertEqual(by_id[e1["entry_id"]]["provenance"]["contributed_by_shard"], s1["shard_id"])
        self.assertEqual(by_id[e1["entry_id"]]["provenance"]["shard_label"], "Mind Alpha")
        self.assertEqual(by_id[e2["entry_id"]]["provenance"]["contributed_by_shard"], s2["shard_id"])
        self.assertEqual(by_id[seed["entry_id"]]["provenance"]["origin_mind_id"], MONOLITH_SOURCE_ID)

        # Merged shards cannot be merged or written again
        with self.assertRaises(MonolithError):
            merge_shards(b, shard_id=s1["shard_id"], expected_canon_sha256=CANON)
        with self.assertRaises(MonolithError):
            record_mind_entry(
                b,
                mind_id=s1["shard_id"],
                question="After merge",
                proposal="Should fail",
                provider="hydra-local-core",
                checkpoint_sha256="d" * 64,
                receipt_count=3,
                stop_reason="review_required",
                phases=["calculate", "recalculate", "variation"],
                expected_canon_sha256=CANON,
            )

    def test_split_from_active_shard(self):
        b = init_monolith(CANON)
        b, s1, _ = split_mind(b, label="Parent Shard", expected_canon_sha256=CANON)
        b, _ = record_mind_entry(
            b,
            mind_id=s1["shard_id"],
            question="Parent shard thought",
            proposal="Parent shard proposal",
            provider="hydra-local-core",
            checkpoint_sha256="e" * 64,
            receipt_count=3,
            stop_reason="review_required",
            phases=["calculate", "recalculate", "variation"],
            expected_canon_sha256=CANON,
        )
        b, s2, r2 = split_mind(b, label="Child Shard", parent_id=s1["shard_id"], expected_canon_sha256=CANON)
        self.assertEqual(s2["parent_id"], s1["shard_id"])
        self.assertEqual(s2["inherited_count"], 1)
        self.assertEqual(r2["origin_hash"], b["shards"][s1["shard_id"]]["state_hash"])

    def test_tamper_detection_on_bundle_and_shard(self):
        b = init_monolith(CANON)
        b, s1, _ = split_mind(b, label="Tamper Target", expected_canon_sha256=CANON)

        # 1. Tamper shard label
        tampered_shard = copy.deepcopy(b)
        tampered_shard["shards"][s1["shard_id"]]["label"] = "Evil Override"
        with self.assertRaises(MonolithTamperError):
            verify_bundle(tampered_shard, expected_canon_sha256=CANON)
        with self.assertRaises(MonolithTamperError):
            merge_shards(tampered_shard, shard_id=s1["shard_id"], expected_canon_sha256=CANON)

        # 2. Tamper execution_allowed invariant
        tampered_exec = copy.deepcopy(b)
        tampered_exec["execution_allowed"] = True
        with self.assertRaises(MonolithTamperError):
            verify_bundle(tampered_exec, expected_canon_sha256=CANON)

        # 3. Tamper canon_sha256
        with self.assertRaises(MonolithTamperError):
            verify_bundle(b, expected_canon_sha256="0" * 64)

        # 4. Tamper top-level bundle_hash
        tampered_hash = copy.deepcopy(b)
        tampered_hash["bundle_hash"] = "f" * 64
        with self.assertRaises(MonolithTamperError):
            verify_bundle(tampered_hash, expected_canon_sha256=CANON)

    def test_local_core_provider_contract(self):
        p = LocalCoreProvider({"mind_id": "hydra-source", "label": "Hydra — One Mind Source"})
        self.assertEqual(p.provider_id, "hydra-local-core")
        self.assertEqual(p.interface_version, 1)
        reply = p.propose("Phase: variation.\nQuestion:\nWhat is Hydra?", 512)
        self.assertEqual(reply.provider_id, "hydra-local-core")
        self.assertIn("FACT:", reply.proposal)
        self.assertIn("INFERENCE:", reply.proposal)
        self.assertIn("UNKNOWN:", reply.proposal)


class HydraApiHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls._prev_mem = os.environ.get("HYDRA_MEMORY_DIR")
        cls._prev_key = os.environ.pop("OPENROUTER_API_KEY", None)
        os.environ["HYDRA_MEMORY_DIR"] = cls._tmp.name

        # Reload service and api/index cleanly against temp memory dir
        for mod_name in ("service", "hydra_api_index"):
            sys.modules.pop(mod_name, None)
        spec = importlib.util.spec_from_file_location("hydra_api_index", HYDRA_VERCEL_DIR / "api" / "index.py")
        cls.api_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.api_mod)
        cls.service_mod = sys.modules["service"]

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), cls.api_mod.handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls._tmp.cleanup()
        if cls._prev_mem is not None:
            os.environ["HYDRA_MEMORY_DIR"] = cls._prev_mem
        else:
            os.environ.pop("HYDRA_MEMORY_DIR", None)
        if cls._prev_key is not None:
            os.environ["OPENROUTER_API_KEY"] = cls._prev_key

    def _req(self, method: str, path: str, payload: dict | None = None):
        url = f"http://127.0.0.1:{self.port}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, r.headers.get("Content-Type", ""), r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type", ""), e.read()

    def test_face_and_media_routes(self):
        code, ct, body = self._req("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn("text/html", ct)
        html = body.decode("utf-8")
        for vid in (
            "/media/hydra-welcome.mp4",
            "/media/hydra-monolith-split.mp4",
            "/media/hydra-glowing-threads.mp4",
        ):
            self.assertIn(vid, html)
            m_code, m_ct, m_body = self._req("GET", vid)
            self.assertEqual(m_code, 200, f"media route failed: {vid}")
            self.assertEqual(m_ct, "video/mp4")
            self.assertGreater(len(m_body), 100000)

        # Path traversal must be rejected
        bad_code, _, _ = self._req("GET", "/media/../vercel.json")
        self.assertEqual(bad_code, 404)

    def test_interface_video_and_poster_are_real_files(self):
        # Regression for PR #74: base64 .txt assets were refused by the media
        # route (only .mp4 was served), so the default face fell back to Welcome.
        code, ct, body = self._req("GET", "/")
        self.assertEqual(code, 200)
        html = body.decode("utf-8")
        self.assertNotIn(".b64.txt", html)
        self.assertIn('src: "/media/hydra-interface.mp4"', html)
        self.assertIn('poster: "/media/hydra-interface-poster.jpg"', html)
        self.assertIn("loadVideo(3, true)", html)
        for vid in (
            "/media/hydra-welcome.mp4",
            "/media/hydra-monolith-split.mp4",
            "/media/hydra-glowing-threads.mp4",
        ):
            self.assertIn(vid, html)
        m_code, m_ct, m_body = self._req("GET", "/media/hydra-interface.mp4")
        self.assertEqual(m_code, 200)
        self.assertEqual(m_ct, "video/mp4")
        self.assertEqual(m_body[4:8], b"ftyp")
        p_code, p_ct, p_body = self._req("GET", "/media/hydra-interface-poster.jpg")
        self.assertEqual(p_code, 200)
        self.assertEqual(p_ct, "image/jpeg")
        self.assertEqual(p_body[:3], b"\xff\xd8\xff")
        for bad in ("/media/hydra-interface.mp4.b64.txt", "/media/../vercel.json", "/media/SOURCE_MANIFEST.json"):
            self.assertEqual(self._req("GET", bad)[0], 404, bad)

    def test_voice_interface_controls(self):
        code, ct, body = self._req("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn("text/html", ct)
        html = body.decode("utf-8")
        for marker in (
            "SpeechRecognition",
            "webkitSpeechRecognition",
            "speechSynthesis",
            'id="micBtn"',
            "SPEAK QUESTION",
            'id="voiceReplies"',
            "Voice Replies",
            'id="speakReplyBtn"',
            "SPEAK REPLY",
            "Voice input requires Chrome, Edge, or Safari",
            "/media/hydra-welcome.mp4",
            "/media/hydra-monolith-split.mp4",
            "/media/hydra-glowing-threads.mp4",
        ):
            self.assertIn(marker, html)
        self.assertNotIn("hydra-whole-mind.mp4", html)

    def test_health_and_local_fallback_ask_split_merge_stateless_roundtrip(self):
        code, _, raw = self._req("GET", "/health")
        self.assertEqual(code, 200)
        h = json.loads(raw)
        self.assertTrue(h["ok"])
        self.assertEqual(h["provider"], "hydra-local-core")
        self.assertFalse(h["openrouter_configured"])
        self.assertFalse(h["execution_allowed"])
        self.assertTrue(h["monolith"])

        # 1. Ask One Mind Source
        code, _, raw = self._req("POST", "/ask", {"question": "Who are you, Hydra?"})
        self.assertEqual(code, 200)
        ask_src = json.loads(raw)
        self.assertEqual(ask_src["stop_reason"], "review_required")
        self.assertEqual(ask_src["provider"], "hydra-local-core")
        self.assertFalse(ask_src["openrouter_configured"])
        self.assertFalse(ask_src["execution_allowed"])
        self.assertEqual(ask_src["mind_id"], MONOLITH_SOURCE_ID)
        self.assertEqual(ask_src["receipts"], 3)
        self.assertIn("checkpoint_sha256", ask_src)
        bundle = ask_src["mind_bundle"]

        # 2. Split two shards using rewritten /api/split and ?route=split
        code, _, raw = self._req("POST", "/api/split", {"label": "Shard One", "mind_bundle": bundle})
        self.assertEqual(code, 200)
        sp1 = json.loads(raw)
        shard1_id = sp1["shard"]["shard_id"]
        bundle = sp1["mind_bundle"]

        code, _, raw = self._req("POST", "/api/index?route=split", {"label": "Shard Two", "mind_bundle": bundle})
        self.assertEqual(code, 200)
        sp2 = json.loads(raw)
        shard2_id = sp2["shard"]["shard_id"]
        bundle = sp2["mind_bundle"]

        # 3. Simulate Vercel cold start / different lambda by wiping disk state
        if self.service_mod.MONOLITH_STATE.exists():
            self.service_mod.MONOLITH_STATE.unlink()

        # 4. Ask Shard One and Shard Two independently using ONLY stateless mind_bundle
        code, _, raw = self._req("POST", "/ask", {
            "question": "Explain the Federation divisions",
            "shard_id": shard1_id,
            "mind_bundle": bundle,
        })
        self.assertEqual(code, 200)
        a1 = json.loads(raw)
        self.assertEqual(a1["mind_id"], shard1_id)
        self.assertEqual(a1["provider"], "hydra-local-core")
        bundle = a1["mind_bundle"]

        code, _, raw = self._req("POST", "/ask", {
            "question": "Explain DIR-000 truth gate",
            "shard_id": shard2_id,
            "mind_bundle": bundle,
        })
        self.assertEqual(code, 200)
        a2 = json.loads(raw)
        self.assertEqual(a2["mind_id"], shard2_id)
        bundle = a2["mind_bundle"]

        # 5. Verify /shards shows 2 active shards
        code, _, raw = self._req("POST", "/shards", {"mind_bundle": bundle})
        self.assertEqual(code, 200)
        sh = json.loads(raw)
        self.assertEqual(sh["active_shards"], 2)

        # 6. Wipe disk again and Merge Back to One Mind Source via stateless mind_bundle
        if self.service_mod.MONOLITH_STATE.exists():
            self.service_mod.MONOLITH_STATE.unlink()

        code, _, raw = self._req("POST", "/merge", {"shard_id": "all", "mind_bundle": bundle})
        self.assertEqual(code, 200)
        mg = json.loads(raw)
        self.assertTrue(mg["ok"])
        self.assertEqual(mg["active_shards"], 0)
        self.assertEqual(mg["source_entries"], 3)
        self.assertEqual(mg["merge_receipt"]["entries_added"], 2)

        # 7. Tampered mind_bundle must return HTTP 400
        bad_bundle = copy.deepcopy(mg["mind_bundle"])
        bad_bundle["source"]["label"] = "Tampered"
        code, _, _ = self._req("POST", "/ask", {"question": "Test tamper", "mind_bundle": bad_bundle})
        self.assertEqual(code, 400)

    def test_openrouter_error_falls_back_cleanly_to_local_core(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-openrouter-placeholder"}):
            with patch.object(self.service_mod.LiveProvider, "propose", side_effect=RuntimeError("simulated upstream 503")):
                code, _, raw = self._req("POST", "/ask", {"question": "Fallback check"})
                self.assertEqual(code, 200)
                data = json.loads(raw)
                self.assertEqual(data["provider"], "hydra-local-core")
                self.assertTrue(data["openrouter_configured"])
                self.assertTrue(data["fallback_used"])
                self.assertEqual(data["stop_reason"], "review_required")
                self.assertFalse(data["execution_allowed"])


if __name__ == "__main__":
    unittest.main()
