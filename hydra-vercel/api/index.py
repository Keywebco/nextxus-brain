"""Vercel serverless entry for Hydra. Proposal-only, execution disabled.
Env (Vercel secret store only): optional OPENROUTER_API_KEY, HYDRA_MODEL=openrouter/free.
When OPENROUTER_API_KEY is unset or fails, Hydra cleanly uses hydra-local-core ($0).
Memory is ephemeral /tmp on Vercel; stateless hash-verified mind_bundle tokens
keep split -> independent ask -> merge consistent across serverless invocations.

Routing: Vercel rewrites /, /index.html, /health, /memory, /ask, /split,
/shards, /merge, and /feed (shared-memory live feed, Hydra access switch) to this function with ?route=... while /media/*.mp4 is
served directly as static CDN files (and also supported here for local testing)."""
from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent.parent
MEDIA_DIR = ROOT / "media"
INDEX_HTML = ROOT / "index.html"

sys.path.insert(0, str(ROOT / "hydraen"))
os.environ.setdefault("HYDRA_MEMORY_DIR", "/tmp/hydra-memory")
from monolith import MonolithError, MonolithTamperError  # noqa: E402
from service import (  # noqa: E402
    MAX_BODY_BYTES,
    ask,
    enroll_payload,
    feed_payload,
    health_payload,
    memory_payload,
    merge,
    shards_status,
    split,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from face import FACE_HTML as _FALLBACK_FACE_HTML  # noqa: E402
except Exception:
    _FALLBACK_FACE_HTML = b"<!doctype html><html><body>Hydra</body></html>"

VALID_ROUTES = ("health", "memory", "ask", "face", "split", "shards", "merge", "feed", "enroll")

# Cross-origin access for public Federation pages (Story Engine Blueprint posts to /ask).
# Exact origins only; never "*". The www variants resolve to the same four sites.
CORS_ROUTES = ("ask",)
CORS_ALLOWED_ORIGINS = frozenset({
    "https://next-xus.net",
    "https://next-xus.org",
    "https://next-xus.info",
    "https://next-xus.biz",
    "https://www.next-xus.net",
    "https://www.next-xus.org",
    "https://www.next-xus.info",
    "https://www.next-xus.biz",
})
CORS_ALLOW_METHODS = "POST, OPTIONS"
CORS_ALLOW_HEADERS = "Content-Type, Authorization"


def _route(raw_path: str):
    """Resolve the intended route from a rewritten or direct request path."""
    parsed = urlparse(raw_path)
    path = parsed.path.rstrip("/") or "/"
    route = (parse_qs(parsed.query).get("route") or [""])[0].strip("/")
    if route in VALID_ROUTES:
        return route
    if path.startswith("/media/"):
        return "media"
    for name in ("health", "memory", "ask", "split", "shards", "merge", "feed", "enroll"):
        if path in (f"/{name}", f"/api/{name}"):
            return name
    if path in ("/", "/index.html"):
        return "face"
    if path in ("/api", "/api/index", "/api/index.py"):
        return "health"
    return None


def _load_face_html() -> bytes:
    if INDEX_HTML.exists():
        return INDEX_HTML.read_bytes()
    return _FALLBACK_FACE_HTML


def _bearer(h) -> str | None:
    auth = h.headers.get("Authorization") or ""
    return auth[7:].strip() or None if auth.lower().startswith("bearer ") else None


class handler(BaseHTTPRequestHandler):
    def _cors_headers(self):
        """Add CORS headers for CORS_ROUTES. Allow-Origin only for exact allowed origins."""
        if _route(self.path) not in CORS_ROUTES:
            return
        self.send_header("Vary", "Origin")
        origin = (self.headers.get("Origin") or "").strip()
        if origin in CORS_ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)

    def _send(self, code: int, obj: dict):
        b = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self._cors_headers()
        self.end_headers()
        self.wfile.write(b)

    def do_OPTIONS(self):
        """CORS preflight. Only CORS_ROUTES answer; other routes return 404."""
        if _route(self.path) not in CORS_ROUTES:
            return self._send(404, {"error": "not found"})
        self.send_response(204)
        self._cors_headers()
        origin = (self.headers.get("Origin") or "").strip()
        if origin in CORS_ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Methods", CORS_ALLOW_METHODS)
            self.send_header("Access-Control-Allow-Headers", CORS_ALLOW_HEADERS)
            self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length", 0))
        if n > MAX_BODY_BYTES:
            raise ValueError("payload too large")
        if n == 0:
            return {}
        data = json.loads(self.rfile.read(n))
        if not isinstance(data, dict):
            raise ValueError("JSON object required")
        return data

    def _serve_media(self):
        parsed = urlparse(self.path)
        name = Path(parsed.path).name
        media_types = {".mp4": "video/mp4", ".jpg": "image/jpeg"}
        suffix = Path(name).suffix.lower()
        if suffix not in media_types or "/" in name or "\\" in name or ".." in name:
            return self._send(404, {"error": "not found"})
        target = (MEDIA_DIR / name).resolve()
        if not target.exists() or target.parent != MEDIA_DIR.resolve():
            return self._send(404, {"error": "media not found"})
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", media_types[suffix])
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = _route(self.path)
        if route == "face":
            body = _load_face_html()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif route == "media":
            self._serve_media()
        elif route == "health":
            self._send(200, health_payload())
        elif route == "memory":
            self._send(200, memory_payload())
        elif route == "shards":
            self._send(200, shards_status(auth_token=_bearer(self)))
        elif route == "feed":
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            try:
                limit = int(q.get("limit") or 20)
            except ValueError:
                limit = 20
            auth = self.headers.get("Authorization") or ""
            token = auth[7:].strip() if auth.lower().startswith("bearer ") else None
            self._send(200, feed_payload(access_raw=q, since=q.get("since"), limit=limit, auth_token=token))
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        route = _route(self.path)
        if route not in ("ask", "split", "merge", "shards", "feed", "enroll"):
            return self._send(404, {"error": "not found"})
        try:
            body = self._read_json()
            if route == "ask":
                self._send(200, ask(
                    body["question"],
                    shard_id=body.get("shard_id"),
                    mind_bundle=body.get("mind_bundle"),
                    shared_memory=body.get("shared_memory"),
                ))
            elif route == "split":
                self._send(200, split(
                    label=body.get("label"),
                    parent_id=body.get("parent_id"),
                    purpose=body.get("purpose"),
                    mind_bundle=body.get("mind_bundle"),
                ))
            elif route == "merge":
                self._send(200, merge(
                    shard_id=body.get("shard_id"),
                    mind_bundle=body.get("mind_bundle"),
                ))
            elif route == "shards":
                self._send(200, shards_status(
                    mind_bundle=body.get("mind_bundle"),
                    access_raw=body.get("shared_memory") or body,
                    auth_token=_bearer(self)))
            elif route == "feed":
                self._send(200, feed_payload(
                    mind_bundle=body.get("mind_bundle"),
                    access_raw=body.get("shared_memory") or body,
                    since=body.get("since"),
                    limit=body.get("limit") or 20,
                    auth_token=_bearer(self),
                ))
            elif route == "enroll":
                self._send(200, enroll_payload(
                    role=body.get("role"), unit_id=body.get("unit_id")))
        except (MonolithTamperError, MonolithError, KeyError, ValueError, TypeError) as e:
            self._send(400, {"error": str(e)[:300]})
        except Exception as e:
            self._send(500, {"error": str(e)[:300]})

    def log_message(self, *a):
        pass
