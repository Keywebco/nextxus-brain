"""CORS tests for Hydra /ask (Story Engine Blueprint on the four Federation sites)."""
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

HYDRA_VERCEL_DIR = Path(__file__).resolve().parent.parent

ALLOWED = [
    "https://next-xus.net",
    "https://next-xus.org",
    "https://next-xus.info",
    "https://next-xus.biz",
    "https://www.next-xus.net",
    "https://www.next-xus.org",
    "https://www.next-xus.info",
    "https://www.next-xus.biz",
]
DENIED = [
    "https://evil.example",
    "http://next-xus.net",
    "https://next-xus.net.evil.example",
    "https://evil.next-xus.net",
    "https://next-xus.com",  # legacy-ok: denied-origin test case
    "null",
]


class HydraCorsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls._prev_mem = os.environ.get("HYDRA_MEMORY_DIR")
        cls._prev_key = os.environ.pop("OPENROUTER_API_KEY", None)
        os.environ["HYDRA_MEMORY_DIR"] = cls._tmp.name
        for mod_name in ("service", "hydra_api_index_cors"):
            sys.modules.pop(mod_name, None)
        spec = importlib.util.spec_from_file_location("hydra_api_index_cors", HYDRA_VERCEL_DIR / "api" / "index.py")
        cls.api_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.api_mod)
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

    def _req(self, method, path, origin=None, payload=None, extra=None):
        url = f"http://127.0.0.1:{self.port}{path}"
        data = json.dumps(payload).encode() if payload is not None else None
        headers = {}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if origin is not None:
            headers["Origin"] = origin
        if extra:
            headers.update(extra)
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def _preflight(self, path, origin):
        return self._req("OPTIONS", path, origin, extra={
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })

    def test_allowlist_is_exact_and_never_wildcard(self):
        self.assertEqual(set(self.api_mod.CORS_ALLOWED_ORIGINS), set(ALLOWED))
        self.assertNotIn("*", self.api_mod.CORS_ALLOWED_ORIGINS)

    def test_preflight_allowed_origins(self):
        for path in ("/ask", "/api/ask", "/api/index?route=ask"):
            for origin in ALLOWED:
                with self.subTest(path=path, origin=origin):
                    code, h, _ = self._preflight(path, origin)
                    self.assertIn(code, (200, 204))
                    self.assertEqual(h.get("Access-Control-Allow-Origin"), origin)
                    self.assertIn("Origin", h.get("Vary", ""))
                    self.assertIn("POST", h.get("Access-Control-Allow-Methods", ""))
                    allow_headers = (h.get("Access-Control-Allow-Headers") or "").lower()
                    self.assertIn("content-type", allow_headers)
                    self.assertIn("authorization", allow_headers)

    def test_preflight_other_origins_get_no_allow_origin(self):
        for origin in DENIED + [None]:
            with self.subTest(origin=origin):
                code, h, _ = self._preflight("/ask", origin)
                self.assertIsNone(h.get("Access-Control-Allow-Origin"))
                self.assertIn("Origin", h.get("Vary", ""))

    def test_post_ask_allowed_origin_gets_header(self):
        for origin in ALLOWED:
            with self.subTest(origin=origin):
                code, h, body = self._req("POST", "/ask", origin, {"question": "Say hello."})
                self.assertEqual(code, 200)
                self.assertEqual(h.get("Access-Control-Allow-Origin"), origin)
                self.assertIn("Origin", h.get("Vary", ""))
                self.assertIn("proposal", json.loads(body))

    def test_post_ask_error_response_still_carries_cors(self):
        code, h, _ = self._req("POST", "/ask", "https://next-xus.net", {"message": "no question field"})
        self.assertEqual(code, 400)
        self.assertEqual(h.get("Access-Control-Allow-Origin"), "https://next-xus.net")

    def test_post_ask_other_origin_gets_no_header(self):
        for origin in DENIED:
            with self.subTest(origin=origin):
                code, h, _ = self._req("POST", "/ask", origin, {"question": "Say hello."})
                self.assertEqual(code, 200)
                self.assertIsNone(h.get("Access-Control-Allow-Origin"))

    def test_other_routes_unchanged(self):
        code, h, body = self._req("GET", "/health", "https://next-xus.net")
        self.assertEqual(code, 200)
        self.assertIsNone(h.get("Access-Control-Allow-Origin"))
        self.assertTrue(json.loads(body).get("free_only"))
        code, h, _ = self._req("OPTIONS", "/feed", "https://next-xus.net")
        self.assertIsNone(h.get("Access-Control-Allow-Origin"))


if __name__ == "__main__":
    unittest.main()
