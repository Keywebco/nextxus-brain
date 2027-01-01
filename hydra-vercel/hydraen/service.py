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
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from alpha_executive import AlphaExecutive
from checkpoint_store import save_checkpoint, load_checkpoint
from live_provider import LiveProvider, model_list
from local_core import LocalCoreProvider
from monolith import (
    reseal_bundle,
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
    bundle_view as shared_bundle_view,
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


MEMORY_API = os.environ.get(
    "HYDRA_MEMORY_API_URL",
    "https://nextxus-free-satellites.vercel.app/api/hydra-memory")


def _memory_call(action, body=None, token=None, timeout=12):
    """Call the durable authenticated memory service. Returns (status, dict)
    or (None, error-dict) when unreachable -- bundle fallback then applies,
    named in the reply, never hidden."""
    req = urllib.request.Request(
        f"{MEMORY_API}?action={action}", method="POST",
        data=json.dumps(body or {}).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {"ok": False, "error": f"memory service HTTP {e.code}"}
    except Exception as e:
        return None, {"ok": False, "error": f"memory service unreachable: {str(e)[:160]}"}


def enroll_payload(role=None, unit_id=None) -> dict:
    """Enroll a unit in durable memory; token shown once to that unit."""
    status, out = _memory_call("enroll", {"role": role, "unit_id": unit_id})
    if status is None:
        return {"ok": False, "durable": False, **out}
    return out


def _public_caller(access):
    """No valid enrolled token: the caller is public, whatever role it claims."""
    public = dict(access)
    public["role"] = "public"
    public["unit_id"] = "anonymous"
    public["authenticated"] = False
    public["visibility"] = "public"
    return public


def _caller_access(access_raw, token=None):
    """Resolve the caller. Identity comes only from a verified unit token;
    without one (missing, invalid, or unverifiable) the caller is public."""
    access = normalize_access(access_raw)
    if not token and isinstance(access_raw, dict):
        token = access_raw.get("auth_token")
    if not token:
        return _public_caller(access)
    verified, _identity = _durable_identity(access, token)
    if not verified.get("authenticated"):
        return _public_caller(access)
    return verified


def _visible_bundle(bundle, access):
    return reseal_bundle(shared_bundle_view(bundle, access))


def _durable_identity(access, token):
    """Verify token with the memory service; identity comes from the
    service, never from claimed role/unit labels."""
    if not token:
        return access, None
    status, out = _memory_call(
        "feed", {"live_feed": False, "limit": 1}, token=token)
    if status == 200 and out.get("authenticated"):
        verified = dict(access)
        verified["role"] = out.get("role") or access["role"]
        verified["unit_id"] = out.get("unit_id") or access["unit_id"]
        verified["authenticated"] = True
        return verified, out
    return access, out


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
        "execution_note": "not executable means Hydra proposes and does not "
                          "act in the world on her own authority; she is "
                          "operational front and back end, living and "
                          "functioning in the Federation sense, gates "
                          "refining while alive",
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


def shards_status(mind_bundle: dict | None = None, access_raw: dict | None = None,
                  auth_token: str | None = None) -> dict:
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR, incoming_bundle=mind_bundle)
    access = _caller_access(access_raw, auth_token)
    out = list_shards(bundle, expected_canon_sha256=ANCHOR)
    view = _visible_bundle(bundle, access)
    out["mind_bundle"] = view
    out["bundle_hash"] = view["bundle_hash"]
    out["source"]["entry_count"] = len(view["source"]["entries"])
    summaries = {x["shard_id"]: x for x in out["shards"]}
    for sid, shard in view["shards"].items():
        if sid in summaries:
            inh = len(shard.get("inherited_entries", []))
            loc = len(shard.get("local_entries", []))
            summaries[sid].update(inherited_count=inh, local_count=loc,
                                  total_memory_count=inh + loc,
                                  state_hash=shard["state_hash"])
    out["source"]["state_hash"] = view["source"]["state_hash"]
    return out


def feed_payload(mind_bundle: dict | None = None, access_raw: dict | None = None,
                 since: str | None = None, limit: int = 20,
                 auth_token: str | None = None) -> dict:
    """Shared-memory live feed: durable store merged with bundle fallback.
    Hydra controls what this unit may access; identity is verified by the
    memory service when a unit token is presented."""
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR, incoming_bundle=mind_bundle)
    token = auth_token or ((access_raw or {}).get("auth_token") if isinstance(access_raw, dict) else None)
    access = _caller_access(access_raw, token)
    out = shared_live_feed(bundle, access, since=since, limit=limit)
    durable_status, durable = (None, {"ok": False, "error": "switch off"})
    if access["live_feed"]:
        durable_status, durable = _memory_call(
            "feed", {"live_feed": True, "since": since, "limit": limit},
            token=token)
    if durable_status == 200 and durable.get("ok"):
        seen = {e.get("entry_id") for e in out["entries"]}
        merged = list(out["entries"]) + [
            e for e in durable.get("entries", []) if e.get("entry_id") not in seen]
        merged.sort(key=lambda e: (str(e.get("recorded_at") or ""),
                                   str(e.get("entry_id") or "")))
        out["entries"] = merged[-max(1, min(50, int(limit or 20))):]
        out["count"] = len(out["entries"])
        out["durable"] = True
        out["durable_entries"] = len(durable.get("entries", []))
        out["authenticated"] = bool(durable.get("authenticated"))
        out["role"] = durable.get("role") or out["role"]
        out["unit_id"] = durable.get("unit_id") or out["unit_id"]
        if out["entries"]:
            last = out["entries"][-1]
            out["next_cursor"] = f"{last.get('recorded_at')}|{last.get('entry_id')}"
    else:
        out["durable"] = False
        out["durable_error"] = durable.get("error")
        out["note"] = "durable store unreachable; bundle fallback only, named not hidden"
    view = _visible_bundle(bundle, access)
    out["bundle_hash"] = view["bundle_hash"]
    out["mind_bundle"] = view
    return out


def split(
    *,
    label: str | None = None,
    parent_id: str | None = None,
    purpose: str | None = None,
    mind_bundle: dict | None = None,
    access_raw: dict | None = None,
    auth_token: str | None = None,
) -> dict:
    # AXIOM gate Dec 31 2026: identity only from verified token; the
    # returned bundle is the caller's visibility view, never the raw bundle.
    access = _caller_access(access_raw, auth_token)
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR, incoming_bundle=mind_bundle)
    new_bundle, shard_summary, split_receipt = split_mind(
        bundle,
        label=label,
        parent_id=(parent_id or MONOLITH_SOURCE_ID),
        purpose=purpose,
        expected_canon_sha256=ANCHOR,
    )
    save_bundle(MONOLITH_STATE, new_bundle)
    view = _visible_bundle(new_bundle, access)
    return {
        "ok": True,
        "execution_allowed": False,
        "shard": shard_summary,
        "split_receipt": split_receipt,
        "active_shards": sum(1 for s in new_bundle["shards"].values() if s["status"] == "active"),
        "bundle_hash": view["bundle_hash"],
        "mind_bundle": view,
    }


def merge(
    *,
    shard_id: str | None = None,
    mind_bundle: dict | None = None,
    access_raw: dict | None = None,
    auth_token: str | None = None,
) -> dict:
    access = _caller_access(access_raw, auth_token)
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR, incoming_bundle=mind_bundle)
    new_bundle, merge_receipt = merge_shards(
        bundle,
        shard_id=shard_id,
        expected_canon_sha256=ANCHOR,
    )
    save_bundle(MONOLITH_STATE, new_bundle)
    view = _visible_bundle(new_bundle, access)
    return {
        "ok": True,
        "execution_allowed": False,
        "merge_receipt": merge_receipt,
        "source_entries": len(view["source"]["entries"]),
        "active_shards": sum(1 for s in new_bundle["shards"].values() if s["status"] == "active"),
        "bundle_hash": view["bundle_hash"],
        "mind_bundle": view,
    }


def ask(
    question: str,
    *,
    shard_id: str | None = None,
    mind_bundle: dict | None = None,
    shared_memory: dict | None = None,
) -> dict:
    bundle = load_or_init_bundle(MONOLITH_STATE, ANCHOR, incoming_bundle=mind_bundle)
    # Jan 1 2027 fix forward: identity only from a verified unit token, as on
    # every other route. A token-less caller is public, whatever role it claims.
    token = (shared_memory or {}).get("auth_token") if isinstance(shared_memory, dict) else None
    access = _caller_access(shared_memory, token)
    recalled = select_context(bundle, access, question)
    durable_recalled = []
    durable_error = None
    if access["live_feed"]:
        d_status, d_out = _memory_call(
            "recall", {"question": question, "live_feed": True,
                       "max_entries": 5}, token=token)
        if d_status == 200 and d_out.get("ok"):
            durable_recalled = d_out.get("entries", [])
            if d_out.get("authenticated"):
                access["authenticated"] = True
                access["role"] = d_out.get("role") or access["role"]
                access["unit_id"] = d_out.get("unit_id") or access["unit_id"]
        else:
            durable_error = d_out.get("error")
    _seen = {e.get("entry_id") for e in recalled}
    for _e in durable_recalled:
        if _e.get("entry_id") not in _seen:
            recalled.append({**_e, "access": {
                "visibility": _e.get("visibility"), "unit_id": _e.get("unit_id"),
                "role": _e.get("role")}})
    recalled = recalled[-5:]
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
            "authenticated": bool(access.get("authenticated")),
            "recalled_entry_ids": [e.get("entry_id") for e in recalled],
            "recalled_count": len(recalled),
            "durable_recalled_count": len(durable_recalled),
            "transport": "polling+durable-blob+bundle-fallback",
            "durable": durable_error is None,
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
    if token:
        w_status, w_out = _memory_call("entries", {
            "entry_id": entry["entry_id"], "mind_id": target_mind_id,
            "question": question, "proposal": result.proposal,
            "visibility": access["visibility"], "provider": provider_id,
            "content_hash": entry.get("content_hash"),
            "recorded_at": entry.get("recorded_at")}, token=token)
        out["shared_memory"]["durable_write"] = bool(
            w_status == 200 and w_out.get("ok"))
        if not out["shared_memory"]["durable_write"]:
            out["shared_memory"]["durable_write_error"] = w_out.get("error")
    else:
        out["shared_memory"]["durable_write"] = False
        out["shared_memory"]["durable_write_note"] = (
            "no unit token; entry kept in bundle only. Enroll this unit "
            "for durable authenticated memory.")
    if durable_error:
        out["shared_memory"]["durable_error"] = durable_error
    view = _visible_bundle(new_bundle, access)
    out.update({
        "entry_id": entry["entry_id"],
        "active_shards": sum(1 for s in new_bundle["shards"].values() if s["status"] == "active"),
        "bundle_hash": view["bundle_hash"],
        "mind_bundle": view,
    })
    return out


def _bearer(h) -> str | None:
    auth = h.headers.get("Authorization") or ""
    return auth[7:].strip() or None if auth.lower().startswith("bearer ") else None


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
            auth = self.headers.get("Authorization") or ""
            tok = auth[7:].strip() if auth.lower().startswith("bearer ") else None
            self._send(200, shards_status(auth_token=tok))
        elif self.path.startswith(("/feed", "/api/feed")):
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            auth = self.headers.get("Authorization") or ""
            tok = auth[7:].strip() if auth.lower().startswith("bearer ") else None
            self._send(200, feed_payload(access_raw=q, since=q.get("since"),
                                         limit=int(q.get("limit") or 20), auth_token=tok))
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        try:
            body = self._read_json()
            if self.path in ("/ask", "/api/ask"):
                _sm = dict(body.get("shared_memory") or {})
                if _bearer(self) and not _sm.get("token"):
                    _sm["token"] = _bearer(self)
                self._send(200, ask(
                    body["question"],
                    shard_id=body.get("shard_id"),
                    mind_bundle=body.get("mind_bundle"),
                    shared_memory=_sm,
                ))
            elif self.path in ("/split", "/api/split"):
                self._send(200, split(
                    label=body.get("label"),
                    parent_id=body.get("parent_id"),
                    purpose=body.get("purpose"),
                    mind_bundle=body.get("mind_bundle"),
                    access_raw=body.get("shared_memory") or body,
                    auth_token=_bearer(self),
                ))
            elif self.path in ("/merge", "/api/merge"):
                self._send(200, merge(
                    shard_id=body.get("shard_id"),
                    mind_bundle=body.get("mind_bundle"),
                    access_raw=body.get("shared_memory") or body,
                    auth_token=_bearer(self),
                ))
            elif self.path in ("/shards", "/api/shards"):
                self._send(200, shards_status(
                    mind_bundle=body.get("mind_bundle"),
                    access_raw=body.get("shared_memory") or body,
                    auth_token=_bearer(self)))
            elif self.path in ("/feed", "/api/feed"):
                self._send(200, feed_payload(
                    mind_bundle=body.get("mind_bundle"),
                    access_raw=body.get("shared_memory") or body,
                    since=body.get("since"),
                    limit=body.get("limit") or 20,
                    auth_token=_bearer(self),
                ))
            elif self.path in ("/enroll", "/api/enroll"):
                self._send(200, enroll_payload(
                    role=body.get("role"), unit_id=body.get("unit_id")))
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
