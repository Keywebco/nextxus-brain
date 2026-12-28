"""Hydra Monolithic Split-and-Rejoin Mind Engine.

Implements Roger Keyserling's monolithic Hydra architecture:
- One Mind Source (hydra-source): unified identity, canon anchor, entries,
  checkpoints, and merge receipts.
- Split / Break Off: any part broken off spawns a full, self-contained Hydra
  mind shard inheriting the complete core, canon anchor, and checkpoint
  snapshot, able to operate independently.
- Independent Operation: both the unified source and any active shard can
  run full AlphaExecutive /ask sessions independently with their own
  receipts and memory entries.
- Merge Back: rejoins one or all active shards into the One Mind Source,
  verifying all state/bundle hashes, deduplicating entries, preserving
  shard provenance, and issuing a tamper-evident merge receipt.

Stateless-safe: every operation accepts and returns a self-contained,
hash-verified mind_bundle JSON dict so split -> ask -> merge works reliably
across stateless Vercel serverless invocations as well as local persistence.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

MONOLITH_SCHEMA = "hydra-monolith-v1"
MONOLITH_SOURCE_ID = "hydra-source"


class MonolithError(ValueError):
    """Base error for invalid monolith operations."""


class MonolithTamperError(MonolithError):
    """Raised when a mind_bundle or shard fails hash/invariant verification."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canonical_bytes(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _sha256_canonical(obj: object) -> str:
    return hashlib.sha256(_canonical_bytes(obj)).hexdigest()


def _compute_source_hash(source: dict) -> str:
    payload = {k: v for k, v in source.items() if k != "state_hash"}
    return _sha256_canonical(payload)


def _compute_shard_hash(shard: dict) -> str:
    payload = {k: v for k, v in shard.items() if k != "state_hash"}
    return _sha256_canonical(payload)


def _compute_bundle_hash(bundle: dict) -> str:
    payload = {k: v for k, v in bundle.items() if k != "bundle_hash"}
    return _sha256_canonical(payload)


def init_monolith(canon_sha256: str) -> dict:
    """Create a fresh, hash-verified One Mind Source bundle."""
    if not isinstance(canon_sha256, str) or not canon_sha256.strip():
        raise MonolithError("canon_sha256 required")
    now = _now_iso()
    origin_hash = _sha256_canonical({
        "schema": MONOLITH_SCHEMA,
        "mind_id": MONOLITH_SOURCE_ID,
        "canon_sha256": canon_sha256,
        "created_at": now,
    })
    source = {
        "mind_id": MONOLITH_SOURCE_ID,
        "kind": "monolith_source",
        "label": "Hydra — One Mind Source",
        "created_at": now,
        "updated_at": now,
        "origin_hash": origin_hash,
        "canon_sha256": canon_sha256,
        "execution_allowed": False,
        "entries": [],
        "merges": [],
    }
    source["state_hash"] = _compute_source_hash(source)
    bundle = {
        "schema": MONOLITH_SCHEMA,
        "canon_sha256": canon_sha256,
        "execution_allowed": False,
        "source": source,
        "shards": {},
    }
    bundle["bundle_hash"] = _compute_bundle_hash(bundle)
    return bundle


def reseal_bundle(bundle: dict) -> dict:
    """Recompute source, shard, and bundle hashes after a visibility view
    removed entries, so the returned mind_bundle still verifies."""
    source = bundle["source"]
    source["state_hash"] = _compute_source_hash(source)
    for shard in bundle["shards"].values():
        shard["state_hash"] = _compute_shard_hash(shard)
    bundle["bundle_hash"] = _compute_bundle_hash(bundle)
    return bundle


def verify_bundle(bundle: dict, expected_canon_sha256: str | None = None) -> dict:
    """Strictly verify a mind_bundle's hashes and safety invariants.

    Raises MonolithTamperError on any mismatch or invariant violation.
    """
    if not isinstance(bundle, dict):
        raise MonolithTamperError("mind_bundle must be a JSON object")
    if bundle.get("schema") != MONOLITH_SCHEMA:
        raise MonolithTamperError(f"unsupported monolith schema: {bundle.get('schema')!r}")
    if bundle.get("execution_allowed") is not False:
        raise MonolithTamperError("execution_allowed invariant violated on bundle")
    canon = bundle.get("canon_sha256")
    if not isinstance(canon, str) or not canon.strip():
        raise MonolithTamperError("missing canon_sha256")
    if expected_canon_sha256 is not None and canon != expected_canon_sha256:
        raise MonolithTamperError("canon_sha256 mismatch")

    source = bundle.get("source")
    if not isinstance(source, dict) or source.get("mind_id") != MONOLITH_SOURCE_ID:
        raise MonolithTamperError("invalid monolith source")
    if source.get("execution_allowed") is not False:
        raise MonolithTamperError("execution_allowed invariant violated on source")
    if source.get("canon_sha256") != canon:
        raise MonolithTamperError("source canon_sha256 mismatch")
    if source.get("state_hash") != _compute_source_hash(source):
        raise MonolithTamperError("source state_hash tamper detected")

    shards = bundle.get("shards")
    if not isinstance(shards, dict):
        raise MonolithTamperError("shards must be a mapping")
    for shard_id, shard in shards.items():
        if not isinstance(shard, dict) or shard.get("shard_id") != shard_id:
            raise MonolithTamperError(f"shard id mismatch for {shard_id!r}")
        if shard.get("execution_allowed") is not False:
            raise MonolithTamperError(f"execution_allowed invariant violated on shard {shard_id}")
        if shard.get("canon_sha256") != canon:
            raise MonolithTamperError(f"canon_sha256 mismatch on shard {shard_id}")
        if shard.get("status") not in ("active", "merged"):
            raise MonolithTamperError(f"invalid status on shard {shard_id}")
        if shard.get("state_hash") != _compute_shard_hash(shard):
            raise MonolithTamperError(f"shard state_hash tamper detected on {shard_id}")

    if bundle.get("bundle_hash") != _compute_bundle_hash(bundle):
        raise MonolithTamperError("bundle_hash tamper detected")
    return bundle


def _shard_summary(shard: dict) -> dict:
    return {
        "shard_id": shard["shard_id"],
        "mind_id": shard["mind_id"],
        "kind": shard["kind"],
        "label": shard["label"],
        "purpose": shard.get("purpose", ""),
        "parent_id": shard["parent_id"],
        "origin_hash": shard["origin_hash"],
        "status": shard["status"],
        "created_at": shard["created_at"],
        "updated_at": shard["updated_at"],
        "merged_at": shard.get("merged_at"),
        "inherited_count": len(shard.get("inherited_entries", [])),
        "local_count": len(shard.get("local_entries", [])),
        "total_memory_count": len(shard.get("inherited_entries", [])) + len(shard.get("local_entries", [])),
        "state_hash": shard["state_hash"],
        "execution_allowed": False,
    }


def split_mind(
    bundle: dict,
    *,
    label: str | None = None,
    parent_id: str = MONOLITH_SOURCE_ID,
    purpose: str | None = None,
    expected_canon_sha256: str | None = None,
) -> tuple[dict, dict, dict]:
    """Break off a full, self-contained Hydra mind shard from source or an active shard."""
    verify_bundle(bundle, expected_canon_sha256=expected_canon_sha256)
    new_bundle = copy.deepcopy(bundle)
    source = new_bundle["source"]
    shards = new_bundle["shards"]

    if parent_id == MONOLITH_SOURCE_ID:
        parent_entries = copy.deepcopy(source["entries"])
        origin_hash = source["state_hash"]
    elif parent_id in shards:
        parent_shard = shards[parent_id]
        if parent_shard["status"] != "active":
            raise MonolithError(f"cannot split from merged shard {parent_id}")
        parent_entries = copy.deepcopy(
            parent_shard["inherited_entries"] + parent_shard["local_entries"]
        )
        origin_hash = parent_shard["state_hash"]
    else:
        raise MonolithError(f"unknown parent_id: {parent_id}")

    now = _now_iso()
    shard_num = len(shards) + 1
    shard_id = f"hydra-shard-{uuid4().hex[:8]}"
    clean_label = (label or "").strip()[:80] or f"Hydra Mind #{shard_num}"
    clean_purpose = (purpose or "").strip()[:240]

    split_receipt = {
        "receipt_type": "monolith_split",
        "shard_id": shard_id,
        "label": clean_label,
        "parent_id": parent_id,
        "origin_hash": origin_hash,
        "canon_sha256": new_bundle["canon_sha256"],
        "inherited_entries": len(parent_entries),
        "created_at": now,
        "execution_allowed": False,
    }
    split_receipt["receipt_sha256"] = _sha256_canonical(split_receipt)

    shard = {
        "shard_id": shard_id,
        "mind_id": shard_id,
        "kind": "full_mind_shard",
        "label": clean_label,
        "purpose": clean_purpose,
        "parent_id": parent_id,
        "origin_hash": origin_hash,
        "canon_sha256": new_bundle["canon_sha256"],
        "execution_allowed": False,
        "status": "active",
        "created_at": now,
        "updated_at": now,
        "merged_at": None,
        "inherited_entries": parent_entries,
        "local_entries": [],
        "split_receipt": split_receipt,
    }
    shard["state_hash"] = _compute_shard_hash(shard)
    shards[shard_id] = shard
    new_bundle["bundle_hash"] = _compute_bundle_hash(new_bundle)
    return new_bundle, _shard_summary(shard), split_receipt


def get_mind_context(bundle: dict, shard_id: str | None = None, *, expected_canon_sha256: str | None = None) -> dict:
    """Return metadata for the target mind (source or active shard)."""
    verify_bundle(bundle, expected_canon_sha256=expected_canon_sha256)
    source = bundle["source"]
    shards = bundle["shards"]
    active_count = sum(1 for s in shards.values() if s["status"] == "active")

    if not shard_id or shard_id == MONOLITH_SOURCE_ID:
        return {
            "mind_id": MONOLITH_SOURCE_ID,
            "shard_id": None,
            "mind_kind": "monolith_source",
            "label": source["label"],
            "origin_hash": source["origin_hash"],
            "state_hash": source["state_hash"],
            "active_shards": active_count,
            "source_entries": len(source["entries"]),
            "local_entries": len(source["entries"]),
        }

    if shard_id not in shards:
        raise MonolithError(f"unknown shard_id: {shard_id}")
    shard = shards[shard_id]
    if shard["status"] != "active":
        raise MonolithError(f"shard {shard_id} is already merged into {MONOLITH_SOURCE_ID}")
    return {
        "mind_id": shard["shard_id"],
        "shard_id": shard["shard_id"],
        "mind_kind": "full_mind_shard",
        "label": shard["label"],
        "origin_hash": shard["origin_hash"],
        "state_hash": shard["state_hash"],
        "active_shards": active_count,
        "source_entries": len(source["entries"]),
        "local_entries": len(shard["local_entries"]),
    }


def record_mind_entry(
    bundle: dict,
    *,
    mind_id: str,
    question: str,
    proposal: str | None,
    provider: str,
    checkpoint_sha256: str | None,
    receipt_count: int,
    stop_reason: str,
    phases: list[str],
    access: dict | None = None,
    expected_canon_sha256: str | None = None,
) -> tuple[dict, dict]:
    """Append a verified session entry to either hydra-source or an active shard."""
    verify_bundle(bundle, expected_canon_sha256=expected_canon_sha256)
    new_bundle = copy.deepcopy(bundle)
    now = _now_iso()

    content_hash = _sha256_canonical({
        "question": question,
        "proposal": proposal or "",
        "checkpoint_sha256": checkpoint_sha256 or "",
    })
    entry = {
        "entry_id": f"ent-{uuid4().hex[:12]}",
        "mind_id": mind_id,
        "question": question[:1000],
        "proposal": (proposal or "")[:4000],
        "provider": provider,
        "checkpoint_sha256": checkpoint_sha256,
        "receipt_count": int(receipt_count),
        "stop_reason": stop_reason,
        "phases": list(phases),
        "content_hash": content_hash,
        "recorded_at": now,
        "access": dict(access) if isinstance(access, dict) else None,
        "provenance": {
            "origin_mind_id": mind_id,
            "contributed_by_shard": None if mind_id == MONOLITH_SOURCE_ID else mind_id,
        },
    }

    if mind_id == MONOLITH_SOURCE_ID:
        src = new_bundle["source"]
        src["entries"].append(entry)
        src["updated_at"] = now
        src["state_hash"] = _compute_source_hash(src)
    else:
        shards = new_bundle["shards"]
        if mind_id not in shards:
            raise MonolithError(f"unknown shard_id: {mind_id}")
        shard = shards[mind_id]
        if shard["status"] != "active":
            raise MonolithError(f"shard {mind_id} is already merged")
        shard["local_entries"].append(entry)
        shard["updated_at"] = now
        shard["state_hash"] = _compute_shard_hash(shard)

    new_bundle["bundle_hash"] = _compute_bundle_hash(new_bundle)
    return new_bundle, entry


def list_shards(bundle: dict, *, expected_canon_sha256: str | None = None) -> dict:
    """Return a clean summary of the One Mind Source and all shards."""
    verify_bundle(bundle, expected_canon_sha256=expected_canon_sha256)
    source = bundle["source"]
    shards_list = [_shard_summary(s) for s in bundle["shards"].values()]
    active = [s for s in shards_list if s["status"] == "active"]
    return {
        "ok": True,
        "schema": MONOLITH_SCHEMA,
        "execution_allowed": False,
        "source": {
            "mind_id": source["mind_id"],
            "kind": source["kind"],
            "label": source["label"],
            "origin_hash": source["origin_hash"],
            "state_hash": source["state_hash"],
            "entry_count": len(source["entries"]),
            "merge_count": len(source["merges"]),
            "created_at": source["created_at"],
            "updated_at": source["updated_at"],
        },
        "shards": shards_list,
        "active_shards": len(active),
        "total_shards": len(shards_list),
        "bundle_hash": bundle["bundle_hash"],
        "mind_bundle": bundle,
    }


def merge_shards(
    bundle: dict,
    *,
    shard_id: str | None = None,
    expected_canon_sha256: str | None = None,
) -> tuple[dict, dict]:
    """Rejoin one or all active shards back into hydra-source with provenance & receipts."""
    verify_bundle(bundle, expected_canon_sha256=expected_canon_sha256)
    new_bundle = copy.deepcopy(bundle)
    source = new_bundle["source"]
    shards = new_bundle["shards"]

    if shard_id and shard_id != "all":
        if shard_id not in shards:
            raise MonolithError(f"unknown shard_id: {shard_id}")
        if shards[shard_id]["status"] != "active":
            raise MonolithError(f"shard {shard_id} is already merged")
        target_ids = [shard_id]
    else:
        target_ids = [sid for sid, s in shards.items() if s["status"] == "active"]
        if not target_ids:
            raise MonolithError("no active shards to merge")

    now = _now_iso()
    source_hash_before = source["state_hash"]
    existing_ids = {e["entry_id"] for e in source["entries"]}
    existing_hashes = {e.get("content_hash") for e in source["entries"] if e.get("content_hash")}

    added_entries = 0
    deduplicated_entries = 0
    merged_summaries = []

    for sid in target_ids:
        shard = shards[sid]
        # Re-verify shard hash explicitly before folding into source
        if shard["state_hash"] != _compute_shard_hash(shard):
            raise MonolithTamperError(f"shard {sid} failed pre-merge hash check")
        shard_added = 0
        shard_dedup = 0
        for entry in shard["local_entries"]:
            eid = entry["entry_id"]
            ch = entry.get("content_hash")
            if eid in existing_ids or (ch and ch in existing_hashes):
                deduplicated_entries += 1
                shard_dedup += 1
                continue
            merged_entry = copy.deepcopy(entry)
            merged_entry["provenance"] = {
                **dict(merged_entry.get("provenance") or {}),
                "contributed_by_shard": sid,
                "shard_label": shard["label"],
                "shard_parent_id": shard["parent_id"],
                "shard_origin_hash": shard["origin_hash"],
                "shard_pre_merge_hash": shard["state_hash"],
                "merged_into": MONOLITH_SOURCE_ID,
                "merged_at": now,
            }
            source["entries"].append(merged_entry)
            existing_ids.add(eid)
            if ch:
                existing_hashes.add(ch)
            added_entries += 1
            shard_added += 1

        shard["status"] = "merged"
        shard["merged_at"] = now
        shard["updated_at"] = now
        shard["state_hash"] = _compute_shard_hash(shard)
        merged_summaries.append({
            "shard_id": sid,
            "label": shard["label"],
            "origin_hash": shard["origin_hash"],
            "entries_added": shard_added,
            "entries_deduplicated": shard_dedup,
        })

    source["updated_at"] = now
    source_hash_after_entries = _compute_source_hash(source)

    merge_receipt = {
        "receipt_type": "monolith_merge",
        "merge_id": f"merge-{uuid4().hex[:10]}",
        "target": MONOLITH_SOURCE_ID,
        "merged_shards": merged_summaries,
        "entries_added": added_entries,
        "entries_deduplicated": deduplicated_entries,
        "source_hash_before": source_hash_before,
        "source_entries_hash_after": source_hash_after_entries,
        "canon_sha256": new_bundle["canon_sha256"],
        "merged_at": now,
        "execution_allowed": False,
    }
    merge_receipt["receipt_sha256"] = _sha256_canonical(merge_receipt)

    source["merges"].append(copy.deepcopy(merge_receipt))
    source["state_hash"] = _compute_source_hash(source)
    new_bundle["bundle_hash"] = _compute_bundle_hash(new_bundle)
    receipt_out = {
        **merge_receipt,
        "source_hash_after": source["state_hash"],
        "bundle_hash_after": new_bundle["bundle_hash"],
    }
    return new_bundle, receipt_out


def load_or_init_bundle(
    state_path: Path,
    canon_sha256: str,
    incoming_bundle: dict | None = None,
) -> dict:
    """Load verified bundle from request token, else disk cache, else initialize fresh."""
    if incoming_bundle is not None:
        return verify_bundle(incoming_bundle, expected_canon_sha256=canon_sha256)
    if state_path.exists():
        try:
            loaded = json.loads(state_path.read_text(encoding="utf-8"))
            return verify_bundle(loaded, expected_canon_sha256=canon_sha256)
        except Exception:
            pass
    bundle = init_monolith(canon_sha256)
    save_bundle(state_path, bundle)
    return bundle


def save_bundle(state_path: Path, bundle: dict) -> None:
    """Persist verified mind_bundle atomically to private memory directory."""
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(bundle, sort_keys=True), encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(state_path)
    except OSError:
        # On read-only serverless filesystems, stateless mind_bundle tokens still work.
        pass
