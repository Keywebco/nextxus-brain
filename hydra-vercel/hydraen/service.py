"""Hydra deployed-intelligence stage: local/host HTTP service.
Proposal-only, execution disabled, private checkpoint memory, receipts.
Endpoints: GET /health  POST /ask {"question": "..."}  GET /memory (counts only)
Bind 127.0.0.1 locally; host sets HYDRA_HOST=0.0.0.0 + PORT + OPENROUTER_API_KEY secret."""
import json, os
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from alpha_executive import AlphaExecutive
from checkpoint_store import save_checkpoint, load_checkpoint
from live_provider import LiveProvider
from offline_integration import manifest_anchor
from recovery_checkpoint import make_checkpoint

ROOT = Path(__file__).resolve().parent.parent
MEM = Path(os.environ.get("HYDRA_MEMORY_DIR", ROOT / "private-memory"))
MEM.mkdir(parents=True, exist_ok=True); os.chmod(MEM, 0o700)
ANCHOR = manifest_anchor((ROOT / "SOURCE_MANIFEST.json").read_bytes())
STATE = MEM / "state.json"

def ask(question):
    result = AlphaExecutive(LiveProvider()).run(question, max_total_units=3072, per_call_units=1024)
    out = {"stop_reason": result.stop_reason, "phases": list(result.phases),
           "receipts": len(result.journal.entries), "execution_allowed": False,
           "proposal": result.proposal}
    if result.stop_reason == "review_required":
        cp = make_checkpoint(result.journal, instance_id=result.instance_id, canon_sha256=ANCHOR)
        save_checkpoint(MEM, cp)
        restored = load_checkpoint(MEM, expected_sha256=cp.sha256,
            expected_instance_id=result.instance_id, expected_canon_sha256=ANCHOR)
        out.update(checkpoint_sha256=cp.sha256, restored_receipts=len(restored.entries))
        STATE.write_text(json.dumps({"last_checkpoint": cp.sha256,
            "updated": datetime.now(timezone.utc).isoformat(),
            "sessions": (json.loads(STATE.read_text()).get("sessions",0)+1 if STATE.exists() else 1)}))
        os.chmod(STATE, 0o600)
    return out

class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj).encode(); self.send_response(code)
        self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"ok": True, "instance": "hydraen-alpha", "provider": "openrouter-free",
                             "execution_allowed": False, "memory": STATE.exists()})
        elif self.path == "/memory":
            self._send(200, json.loads(STATE.read_text()) if STATE.exists() else {"sessions":0})
        else: self._send(404, {"error":"not found"})
    def do_POST(self):
        if self.path != "/ask": return self._send(404, {"error":"not found"})
        try:
            n = int(self.headers.get("Content-Length",0))
            if n > 20000: raise ValueError("too large")
            q = json.loads(self.rfile.read(n))["question"]
            self._send(200, ask(q))
        except Exception as e: self._send(400, {"error": str(e)[:300]})
    def log_message(self, *a): pass

if __name__ == "__main__":
    host = os.environ.get("HYDRA_HOST","127.0.0.1"); port = int(os.environ.get("PORT","8765"))
    print(f"hydra service {host}:{port}", flush=True)
    ThreadingHTTPServer((host,port), H).serve_forever()
