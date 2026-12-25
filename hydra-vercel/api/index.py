"""Vercel serverless entry for Hydra. Proposal-only, execution disabled.
Env (Vercel secret store only): OPENROUTER_API_KEY, HYDRA_MODEL=openrouter/free.
Memory is ephemeral /tmp on Vercel; checkpoint counts only, no private data served."""
import json, os, sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hydraen"))
os.environ.setdefault("HYDRA_MEMORY_DIR", "/tmp/hydra-memory")
from service import ask, STATE  # noqa: E402

class handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith("/health"):
            self._send(200, {"ok": True, "instance": "hydraen-alpha",
                             "provider": "openrouter-free",
                             "execution_allowed": False, "memory": STATE.exists()})
        elif self.path.startswith("/memory"):
            self._send(200, json.loads(STATE.read_text()) if STATE.exists() else {"sessions": 0})
        else:
            self._send(404, {"error": "not found"})
    def do_POST(self):
        if not self.path.startswith("/ask"):
            return self._send(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 20000: raise ValueError("too large")
            q = json.loads(self.rfile.read(n))["question"]
            self._send(200, ask(q))
        except Exception as e:
            self._send(400, {"error": str(e)[:300]})
    def log_message(self, *a): pass
