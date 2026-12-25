"""Vercel serverless entry for Hydra. Proposal-only, execution disabled.
Env (Vercel secret store only): OPENROUTER_API_KEY, HYDRA_MODEL=openrouter/free.
Memory is ephemeral /tmp on Vercel; checkpoint counts only, no private data served.

Routing: Vercel rewrites /health, /memory and /ask to this function, so the
handler sees /api/index, not the public path. vercel.json therefore passes
?route=health|memory|ask, and a bare /api/index (or /) is treated as health.
Direct /health, /memory, /ask paths are still honoured for local testing."""
import json, os, sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hydraen"))
os.environ.setdefault("HYDRA_MEMORY_DIR", "/tmp/hydra-memory")
from service import ask, STATE  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from face import FACE_HTML  # noqa: E402

def _route(raw_path):
    """Resolve the intended route from a rewritten or direct request path."""
    parsed = urlparse(raw_path)
    path = parsed.path.rstrip("/") or "/"
    route = (parse_qs(parsed.query).get("route") or [""])[0].strip("/")
    if route in ("health", "memory", "ask", "face"):
        return route
    if path in ("/health", "/memory", "/ask"):
        return path.strip("/")
    # Bare function invocation: Vercel rewrite target with no route hint,
    # direct /api/index, /api/index.py, or site root -> health.
    if path in ("/", "/index.html"):
        return "face"
    if path in ("/api", "/api/index", "/api/index.py"):
        return "health"
    return None

class handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        route = _route(self.path)
        if route == "face":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(FACE_HTML)))
            self.end_headers(); self.wfile.write(FACE_HTML)
        elif route == "health":
            self._send(200, {"ok": True, "instance": "hydraen-alpha",
                             "provider": "openrouter-free",
                             "execution_allowed": False, "memory": STATE.exists()})
        elif route == "memory":
            self._send(200, json.loads(STATE.read_text()) if STATE.exists() else {"sessions": 0})
        else:
            self._send(404, {"error": "not found"})
    def do_POST(self):
        if _route(self.path) != "ask":
            return self._send(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 20000: raise ValueError("too large")
            q = json.loads(self.rfile.read(n))["question"]
            self._send(200, ask(q))
        except Exception as e:
            self._send(400, {"error": str(e)[:300]})
    def log_message(self, *a): pass
