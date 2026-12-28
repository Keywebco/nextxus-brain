"""Hydra deployed-intelligence stage: local/host HTTP service.
Proposal-only, execution disabled, private checkpoint memory, receipts,
monolithic split-and-rejoin mind engine, and zero-key hydra-local-core fallback.
Endpoints:
  GET  /health
  GET  /memory   (counts only)
  GET  /shards   (One Mind Source + shards status & mind_bundle)
  POST /ask      {"question": "...", "shard_id": optional, "mind_bundle": optional}
  POST /split    {"label": optional, "parent_id": optional, "purpose": optional, "mind_bundle": optional}
  POST /merge    {"shard_id": optional, "mind_bundle": optional}
  GET/POST /feed shared-memory live feed (Hydra access switch; ?live_feed=0 turns it off)
  POST /ask also accepts "shared_memory": {"role","unit_id","live_feed","visibility"}
Bind 127.0.0.1 locally; host sets HYDRA_HOST=0.0.0.0 + PORT + optional OPENROUTER_API_KEY secret."""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from alpha_executive import AlphaExecutive
from checkpoint_store import save_checkpoint, load_checkpoint
from live_provider import LiveProvider, model_list
from local_core import LocalCoreProvider
from monolith import (
    MONOLITH_SOURCE_ID,
    MonolithError,
    MonolithTamperError,
    get_mind_context,
    list_shards,
    load_or_init_bundle,
    merge_shards,
    record_mind_entry,
    save_bundle,
    split_mind,
)
from offline_integration import manifest_anchor
from recovery_checkpoint import make_checkpoint
from shared_memory import (
    context_block,
    live_feed as shared_live_feed,
    normalize_access,
    select_context,
    status as shared_memory_status,
)

ROOT = Path(__file__).resolve().parent.parent
MEM = Path(os.environ.get("HYDRA_MEMORY_DIR", ROOT / "private-memory"))
MEM.mkdir(parents=True, exist_ok=True)
try:
    os.chmod(MEM, 0o700)
except OSError:
    pass

ANCHOR = manifest_anchor((ROOT / "SOURCE_MANIFEST.json").read_bytes())
STATE = MEM / "state.json"
MONOLITH_STATE = MEM / "monolith_state.json"
MAX_BODY_BYTES = 512 * 1024


def _openrouter_configured() -> bool:
    return bool((os.environ.get("OPENROUTER_API_KEY") or "").strip())


def _run_executive(question: str, *, instance_id: str, mind_context: dict):
    """Run AlphaExecutive using OpenRouter when configured, falling back to hydra-local-core."""
    openrouter_ready = _openrouter_configured()
    fallback_used = False
    fallback_reason = None
    provider_meta = {
        "free_only": True,
        "model": None,
        "actual_model": None,
        "cost_usd": 0,
        "max_price_usd_per_million": {"prompt": 0, "completion": 0},
    }

    if openrouter_ready:
        try:
            primary = LiveProvider()
            result = AlphaExecutive(primary, instance_id=instance_id).run(
                question, max_total_units=6144, per_call_units=2048
            )
            provider_meta.update({
                "model": primary.last_model,
                "actual_model": primary.last_actual_model,
                "cost_usd": primary.total_cost_usd,
            })
            if result.stop_reason == "review_required":
                return result, primary.provider_id, openrouter_ready, False, None, provider_meta
            fallback_used = True
            fallback_reason = f"openrouter_stop:{result.stop_reason}"
        except Exception as e:
            fallback_used = True
            fallback_reason = f"openrouter_error:{str(e)[:180]}"
            try:
                provider_meta.update({
                    "model": primary.last_model,
                    "actual_model": primary.last_actual_model,
                    "cost_usd": primary.total_cost_usd,
                })
            except Exception:
                pass
    else:
        fallback_used = True
        fallback_reason = "openrouter_key_not_configured"

    local = LocalCoreProvider(mind_context=mind_context)
    result = AlphaExecutive(local, instance_id=instance_id).run(
        question, max_total_units=6144, per_call_units=2048
    )
    return result, local.provider_id, openrouter_ready, fallback_used, fallback_reason, provider_meta


def health_payload() -> dict:
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR)
    active_shards = sum(1 for s in bundle["shards"].values() if s["status"] == "active")
    openrouter_ready = _openrouter_configured()
    return {
        "ok": True,
        "instance": "hydraen-alpha",
        "provider": "openrouter-free" if openrouter_ready else "hydra-local-core",
        "openrouter_configured": openrouter_ready,
        "free_only": True,
        "models": model_list(),
        "max_price_usd_per_million": {"prompt": 0, "completion": 0},
        "paid_fallback": False,
        "fallback_provider": "hydra-local-core",
        "monolith": True,
        "source_id": MONOLITH_SOURCE_ID,
        "active_shards": active_shards,
        "total_shards": len(bundle["shards"]),
        "execution_allowed": False,
        "memory": STATE.exists() or MONOLITH_STATE.exists(),
        "approximation_system": "faith-pi: premise named, finite approximation "
                                "inside tolerance, error measured, reversible, evolved",
        "shared_memory": shared_memory_status(),
    }


def memory_payload() -> dict:
    base = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"sessions": 0}
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR)
    base.update({
        "monolith_source_entries": len(bundle["source"]["entries"]),
        "monolith_merges": len(bundle["source"]["merges"]),
        "active_shards": sum(1 for s in bundle["shards"].values() if s["status"] == "active"),
        "total_shards": len(bundle["shards"]),
        "bundle_hash": bundle["bundle_hash"],
        "execution_allowed": False,
    })
    return base


def shards_status(mind_bundle: dict | None = None) -> dict:
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR, incoming_bundle=mind_bundle)
    return list_shards(bundle, expected_canon_sha256=ANCHOR)


def feed_payload(mind_bundle: dict | None = None, access_raw: dict | None = None,
                 since: str | None = None, limit: int = 20) -> dict:
    """Shared-memory live feed: Hydra controls what this unit may access."""
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR, incoming_bundle=mind_bundle)
    access = normalize_access(access_raw)
    out = shared_live_feed(bundle, access, since=since, limit=limit)
    out["bundle_hash"] = bundle["bundle_hash"]
    out["mind_bundle"] = bundle
    return out


def split(
    *,
    label: str | None = None,
    parent_id: str | None = None,
    purpose: str | None = None,
    mind_bundle: dict | None = None,
) -> dict:
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR, incoming_bundle=mind_bundle)
    new_bundle, shard_summary, split_receipt = split_mind(
        bundle,
        label=label,
        parent_id=(parent_id or MONOLITH_SOURCE_ID),
        purpose=purpose,
        expected_canon_sha256=ANCHOR,
    )
    save_bundle(MONOLITH_STATE, new_bundle)
    return {
        "ok": True,
        "execution_allowed": False,
        "shard": shard_summary,
        "split_receipt": split_receipt,
        "active_shards": sum(1 for s in new_bundle["shards"].values() if s["status"] == "active"),
        "bundle_hash": new_bundle["bundle_hash"],
        "mind_bundle": new_bundle,
    }


def merge(
    *,
    shard_id: str | None = None,
    mind_bundle: dict | None = None,
) -> dict:
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR, incoming_bundle=mind_bundle)
    new_bundle, merge_receipt = merge_shards(
        bundle,
        shard_id=shard_id,
        expected_canon_sha256=ANCHOR,
    )
    save_bundle(MONOLITH_STATE, new_bundle)
    return {
        "ok": True,
        "execution_allowed": False,
        "merge_receipt": merge_receipt,
        "source_entries": len(new_bundle["source"]["entries"]),
        "active_shards": sum(1 for s in new_bundle["shards"].values() if s["status"] == "active"),
        "bundle_hash": new_bundle["bundle_hash"],
        "mind_bundle": new_bundle,
    }


def ask(
    question: str,
    *,
    shard_id: str | None = None,
    mind_bundle: dict | None = None,
    shared_memory: dict | None = None,
) -> dict:
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR, incoming_bundle=mind_bundle)
    access = normalize_access(shared_memory)
    recalled = select_context(bundle, access, question)
    block = context_block(recalled)
    effective_question = f"{block}\n\nQUESTION: {question}" if block else question
    ctx = get_mind_context(bundle, shard_id=shard_id, expected_canon_sha256=ANCHOR)
    target_mind_id = ctx["mind_id"]
    instance_id = "hydraen-alpha" if target_mind_id == MONOLITH_SOURCE_ID else f"hydraen-alpha:{target_mind_id}"

    _t0 = time.monotonic()
    result, provider_id, openrouter_ready, fallback_used, fallback_reason, provider_meta = _run_executive(
        effective_question, instance_id=instance_id, mind_context=ctx
    )
    _elapsed = round(time.monotonic() - _t0, 1)

    out = {
        "stop_reason": result.stop_reason,
        "phases": list(result.phases),
        "receipts": len(result.journal.entries),
        "execution_allowed": False,
        "proposal": result.proposal,
        "provider": provider_id,
        "openrouter_configured": openrouter_ready,
        "fallback_used": fallback_used,
        "free_only": provider_meta["free_only"],
        "model": provider_meta["model"],
        "actual_model": provider_meta["actual_model"],
        "cost_usd": provider_meta["cost_usd"],
        "max_price_usd_per_million": provider_meta["max_price_usd_per_million"],
        "mind_id": target_mind_id,
        "shard_id": ctx["shard_id"],
        "mind_kind": ctx["mind_kind"],
        "mind_label": ctx["label"],
        "shared_memory": {
            "live_feed": access["live_feed"],
            "switch": "on" if access["live_feed"] else "off",
            "role": access["role"],
            "unit_id": access["unit_id"],
            "visibility_written": access["visibility"],
            "authenticated": False,
            "recalled_entry_ids": [e.get("entry_id") for e in recalled],
            "recalled_count": len(recalled),
            "transport": "polling+bundle-token",
            "durable": False,
            "cost_usd": 0,
        },
    }
    if fallback_reason:
        out["fallback_reason"] = fallback_reason
    # Faith/pi approximation, measured (Roger teaching Dec 28, 2026): the
    # premise is named, the answer is a finite approximation, and the error
    # is reported with it instead of hidden behind the words.
    out["approximation"] = {
        "system": "faith-pi",
        "premise": "free-model proposal, unverified; truth above comfort; "
                   "no authority, execution disabled",
        "tolerance": "answer inside host time limit, cost exactly 0, "
                     "fallback named if used",
        "measured_error": {
            "elapsed_s": _elapsed,
            "proposal_words": len((result.proposal or "").split()),
            "phases_completed": list(result.phases),
            "fallback_used": fallback_used,
            "cost_usd": provider_meta["cost_usd"],
            "actual_model": provider_meta["actual_model"],
        },
        "verification": "unverified proposal; independent review required",
        "evolve": "next iteration narrows error by evidence, not by claim",
    }

    checkpoint_sha = None
    if result.stop_reason == "review_required":
        cp = make_checkpoint(result.journal, instance_id=result.instance_id, canon_sha256=ANCHOR)
        save_checkpoint(MEM, cp)
        restored = load_checkpoint(
            MEM,
            expected_sha256=cp.sha256,
            expected_instance_id=result.instance_id,
            expected_canon_sha256=ANCHOR,
        )
        checkpoint_sha = cp.sha256
        out.update(checkpoint_sha256=cp.sha256, restored_receipts=len(restored.entries))
        sessions = (json.loads(STATE.read_text(encoding="utf-8")).get("sessions", 0) + 1) if STATE.exists() else 1
        STATE.write_text(
            json.dumps({
                "last_checkpoint": cp.sha256,
                "updated": datetime.now(timezone.utc).isoformat(),
                "sessions": sessions,
            }),
            encoding="utf-8",
        )
        try:
            os.chmod(STATE, 0o600)
        except OSError:
            pass

    new_bundle, entry = record_mind_entry(
        bundle,
        mind_id=target_mind_id,
        question=question,
        proposal=result.proposal,
        provider=provider_id,
        checkpoint_sha256=checkpoint_sha,
        receipt_count=len(result.journal.entries),
        stop_reason=result.stop_reason,
        phases=list(result.phases),
        access=access,
        expected_canon_sha256=ANCHOR,
    )
    save_bundle(MONOLITH_STATE, new_bundle)
    out.update({
        "entry_id": entry["entry_id"],
        "active_shards": sum(1 for s in new_bundle["shards"].values() if s["status"] == "active"),
        "bundle_hash": new_bundle["bundle_hash"],
        "mind_bundle": new_bundle,
    })
    return out


class H(BaseHTTPRequestHandler):
    def _send(self, code: int, obj: dict):
        b = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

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

    def do_GET(self):
        if self.path == "/health":
            self._send(200, health_payload())
        elif self.path == "/memory":
            self._send(200, memory_payload())
        elif self.path in ("/shards", "/api/shards"):
            self._send(200, shards_status())
        elif self.path.startswith(("/feed", "/api/feed")):
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            self._send(200, feed_payload(access_raw=q, since=q.get("since"),
                                         limit=int(q.get("limit") or 20)))
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            body = self._read_json()
            if self.path in ("/ask", "/api/ask"):
                self._send(200, ask(
                    body["question"],
                    shard_id=body.get("shard_id"),
                    mind_bundle=body.get("mind_bundle"),
                    shared_memory=body.get("shared_memory"),
                ))
            elif self.path in ("/split", "/api/split"):
                self._send(200, split(
                    label=body.get("label"),
                    parent_id=body.get("parent_id"),
                    purpose=body.get("purpose"),
                    mind_bundle=body.get("mind_bundle"),
                ))
            elif self.path in ("/merge", "/api/merge"):
                self._send(200, merge(
                    shard_id=body.get("shard_id"),
                    mind_bundle=body.get("mind_bundle"),
                ))
            elif self.path in ("/shards", "/api/shards"):
                self._send(200, shards_status(mind_bundle=body.get("mind_bundle")))
            elif self.path in ("/feed", "/api/feed"):
                self._send(200, feed_payload(
                    mind_bundle=body.get("mind_bundle"),
                    access_raw=body.get("shared_memory") or body,
                    since=body.get("since"),
                    limit=body.get("limit") or 20,
                ))
            else:
                self._send(404, {"error": "not found"})
        except (MonolithTamperError, MonolithError, KeyError, ValueError, TypeError) as e:
            self._send(400, {"error": str(e)[:300]})
        except Exception as e:
            self._send(500, {"error": str(e)[:300]})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    host = os.environ.get("HYDRA_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8765"))
    print(f"hydra service {host}:{port}", flush=True)
    ThreadingHTTPServer((host, port), H).serve_forever()
