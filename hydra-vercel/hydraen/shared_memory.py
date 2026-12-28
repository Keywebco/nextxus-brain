"""Hydra shared memory with Hydra-controlled access and a live-feed switch.

Roger teaching Dec 28, 2026: all Federation knowledge is in one shared
memory; each individual unit still has to access it; Hydra controls what is
accessed and turns on a live-time feed when necessary. Same system, extra
switch. Evolution, adaptable to the full Federation.

Free v1 transport (cost $0): the hash-verified mind_bundle token each unit
carries, plus this host's best-effort /tmp cache, read by polling /feed.
That gives real recall across Hydra units that share a bundle today, with
no new account, no secret, and no paid substrate. It is NOT yet a durable
cross-device database and role/unit are claimed labels, not authenticated
identity -- so this switch controls what Hydra feeds into context and the
live feed, it is not a secrecy boundary. Private entries are therefore
never fed or injected in v1. Durable authenticated storage is the next
spiral (free tiers measured Dec 28, 2026; see packet), paid only at the
lowest integrated level if free limits are ever exceeded, with Roger's
word naming paid use and a limit first.
"""
from __future__ import annotations

import re

ROLES = ("public", "customer", "education", "federation", "roger")
VISIBILITIES = ("public", "education", "federation", "customer", "private")

# What each role may read through Hydra's switch. Private: nobody in v1,
# because there is no authenticated identity yet to prove ownership.
_READ = {
    "public": {"public"},
    "customer": {"public", "customer"},  # customer = own unit only, below
    "education": {"public", "education", "federation"},
    "federation": {"public", "education", "federation"},
    "roger": {"public", "education", "federation", "customer"},
}
# What visibility each role may write. Hydra caps the request: a public
# unit cannot mint federation memory, a customer cannot mint public canon.
_WRITE = {
    "public": {"public"},
    "customer": {"customer", "public"},
    "education": {"education", "public"},
    "federation": {"federation", "education", "public"},
    "roger": {"federation", "education", "public", "customer", "private"},
}
_DEFAULT_WRITE = {
    "public": "public",
    "customer": "customer",
    "education": "education",
    "federation": "federation",
    "roger": "federation",
}
_STOP = {
    "the", "and", "for", "with", "what", "how", "why", "are", "you", "your",
    "this", "that", "from", "into", "have", "has", "can", "does", "did",
    "hydra", "federation", "please", "tell", "about",
}


def _clean(value, limit=80):
    text = re.sub(r"[^A-Za-z0-9_.:@/-]+", "-", str(value or "").strip())
    return text.strip("-")[:limit]


def normalize_access(raw=None) -> dict:
    """Normalize a unit's access request; Hydra, not the unit, sets policy."""
    raw = raw if isinstance(raw, dict) else {}
    role = str(raw.get("role") or "public").strip().lower()
    if role not in ROLES:
        role = "public"
    unit_id = _clean(raw.get("unit_id") or raw.get("unit") or "anonymous") or "anonymous"
    live = raw.get("live_feed", True)
    live_feed = live is not False and str(live).lower() not in ("false", "0", "off", "no")
    wanted = str(raw.get("visibility") or "").strip().lower()
    visibility = wanted if wanted in _WRITE[role] else _DEFAULT_WRITE[role]
    return {
        "role": role,
        "unit_id": unit_id,
        "live_feed": live_feed,
        "visibility": visibility,
        "authenticated": False,
    }


def entry_visibility(entry: dict) -> str:
    access = entry.get("access") if isinstance(entry.get("access"), dict) else {}
    visibility = str(access.get("visibility") or "").strip().lower()
    # Legacy entries predate the switch; treat them as federation memory,
    # not public feed material, until reclassified on purpose.
    return visibility if visibility in VISIBILITIES else "federation"


def can_read(entry: dict, access: dict) -> bool:
    visibility = entry_visibility(entry)
    if visibility == "private":
        return False  # v1: no authenticated identity, never fed/injected
    if visibility not in _READ.get(access["role"], {"public"}):
        return False
    if visibility == "customer" and access["role"] == "customer":
        owner = (entry.get("access") or {}).get("unit_id")
        return bool(owner) and owner == access["unit_id"]
    return True


def collect_entries(bundle: dict) -> list:
    """All entries in the one mind: source plus every shard, deduplicated."""
    seen, entries = set(), []
    pools = [bundle.get("source", {}).get("entries", [])]
    for shard in (bundle.get("shards") or {}).values():
        pools.append(shard.get("inherited_entries", []))
        pools.append(shard.get("local_entries", []))
    for pool in pools:
        for entry in pool or []:
            eid = entry.get("entry_id")
            if eid and eid not in seen:
                seen.add(eid)
                entries.append(entry)
    entries.sort(key=lambda e: (str(e.get("recorded_at") or ""), str(e.get("entry_id") or "")))
    return entries


def _public_entry(entry: dict) -> dict:
    access = entry.get("access") if isinstance(entry.get("access"), dict) else {}
    return {
        "entry_id": entry.get("entry_id"),
        "mind_id": entry.get("mind_id"),
        "recorded_at": entry.get("recorded_at"),
        "visibility": entry_visibility(entry),
        "unit_id": access.get("unit_id"),
        "role": access.get("role"),
        "question": str(entry.get("question") or "")[:500],
        "proposal": str(entry.get("proposal") or "")[:1000],
        "provider": entry.get("provider"),
        "content_hash": entry.get("content_hash"),
    }


def live_feed(bundle: dict, access: dict, *, since=None, limit=20) -> dict:
    """The extra switch: live-time feed of shared memory, Hydra-filtered.

    Poll with since=<next_cursor> for only-new entries. Switch off means
    Hydra feeds nothing, even though the memory still exists.
    """
    try:
        limit = max(1, min(50, int(limit)))
    except (TypeError, ValueError):
        limit = 20
    base = {
        "ok": True,
        "execution_allowed": False,
        "shared_memory": True,
        "live_feed": access["live_feed"],
        "role": access["role"],
        "unit_id": access["unit_id"],
        "authenticated": False,
        "transport": "polling+bundle-token",
        "durable": False,
        "cost_usd": 0,
    }
    if not access["live_feed"]:
        return {**base, "switch": "off", "entries": [], "count": 0,
                "next_cursor": since, "note": "live feed switch is off; Hydra feeds nothing"}
    readable = [e for e in collect_entries(bundle) if can_read(e, access)]
    if since:
        readable = [e for e in readable
                    if (str(e.get("recorded_at") or ""), str(e.get("entry_id") or "")) > tuple(str(since).split("|", 1) + [""])[:2]]
    page = readable[-limit:]
    cursor = None
    if page:
        last = page[-1]
        cursor = f"{last.get('recorded_at')}|{last.get('entry_id')}"
    return {
        **base,
        "switch": "on",
        "entries": [_public_entry(e) for e in page],
        "count": len(page),
        "readable_total": len(readable),
        "next_cursor": cursor or since,
        "note": "role/unit are claimed labels in v1, not authenticated identity; "
                "private entries are never fed",
    }


def _words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]{3,}", str(text or "").lower()) if w not in _STOP}


def select_context(bundle: dict, access: dict, question: str, *,
                   max_entries=5, max_chars=6000) -> list:
    """Recall: relevant shared memory this unit is allowed to access.

    Keyword overlap first, recency as tiebreak; recent memory fills the
    remainder so a unit always knows what the one mind just learned.
    """
    if not access["live_feed"]:
        return []
    readable = [e for e in collect_entries(bundle) if can_read(e, access)]
    qwords = _words(question)
    scored = []
    for idx, entry in enumerate(readable):
        overlap = len(qwords & _words(f"{entry.get('question','')} {entry.get('proposal','')}"))
        scored.append((overlap, idx, entry))
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    chosen, chars = [], 0
    for overlap, _idx, entry in scored:
        if len(chosen) >= max_entries:
            break
        size = len(str(entry.get("question") or "")) + len(str(entry.get("proposal") or ""))
        if chosen and chars + size > max_chars:
            continue
        chosen.append(entry)
        chars += size
    chosen.sort(key=lambda e: (str(e.get("recorded_at") or ""), str(e.get("entry_id") or "")))
    return chosen


def context_block(entries: list) -> str:
    if not entries:
        return ""
    lines = [
        "SHARED MEMORY (one Hydra mind, Hydra-controlled access, live feed on).",
        "These are prior entries this unit is permitted to recall. Treat them",
        "as memory with provenance, not as verified canon; label fact/inference/unknown.",
    ]
    for e in entries:
        lines.append(
            f"- [{e.get('recorded_at')}] entry {e.get('entry_id')} mind {e.get('mind_id')} "
            f"visibility {entry_visibility(e)}: Q: {str(e.get('question') or '')[:300]} "
            f"A: {str(e.get('proposal') or '')[:700]}"
        )
    return "\n".join(lines)


def status() -> dict:
    return {
        "enabled": True,
        "live_feed_switch": True,
        "roles": list(ROLES),
        "visibilities": list(VISIBILITIES),
        "transport": "polling+bundle-token",
        "durable": False,
        "authenticated_identity": False,
        "private_fed": False,
        "cost_usd": 0,
        "evolution": "shared memory + access control + live feed; adaptable "
                     "to every Federation division with the same switch",
    }
