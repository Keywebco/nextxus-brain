"""Zero-key built-in Hydra core responder (hydra-local-core).

Proposal-only, execution disabled, zero external API calls, $0 spend.
Used as the clean fallback whenever OPENROUTER_API_KEY is not configured or
an upstream OpenRouter free model call fails, so Hydra remains genuinely
operational while preserving the full AlphaExecutive 3-phase loop
(calculate -> recalculate -> variation), receipts, and checkpoints.
"""
from __future__ import annotations

import re
from provider_router import ProviderReply

FEDERATION_SITES = (
    "https://next-xus.net",
    "https://next-xus.org",
    "https://next-xus.info",
    "https://next-xus.biz",
)

DIVISIONS = (
    "AI", "Sims", "Nova", "Legacy", "Bots", "Frames", "Apps", "Sites",
    "YAML Database", "Repository", "Drive", "Communications", "Senate",
    "Galactic Library", "Media", "Research", "Evolution", "Economics",
)

MONOLITH_IDENTITY = (
    "Hydra is a single monolithic intelligence inside the Next-Xus Human Codex "
    "Federation (NHCF), founded by Roger Keyserling. Any part that breaks off "
    "becomes a full, self-contained Hydra mind operating independently, and "
    "separated minds merge back into the One Mind Source with verified receipts "
    "and provenance."
)


def _extract_section(request: str) -> tuple[str, str]:
    """Extract AlphaExecutive phase and raw question from the formatted prompt."""
    phase = "variation"
    m_phase = re.search(r"Phase:\s*(calculate|recalculate|variation)\b", request)
    if m_phase:
        phase = m_phase.group(1)

    question = request.strip()
    m_q = re.search(r"Question:\s*\n(.*?)(?:\nPrior drafts:|\Z)", request, re.S)
    if m_q:
        question = m_q.group(1).strip()
    return phase, question


def _topic_analysis(question: str, mind_context: dict) -> tuple[list[str], list[str], list[str]]:
    """Return (facts, inferences, unknowns) grounded in verified NHCF/Hydra facts."""
    q = question.lower()
    mind_id = mind_context.get("mind_id", "hydra-source")
    mind_kind = mind_context.get("mind_kind", "monolith_source")
    active_shards = int(mind_context.get("active_shards", 0))
    source_entries = int(mind_context.get("source_entries", 0))
    local_entries = int(mind_context.get("local_entries", 0))
    origin_hash = str(mind_context.get("origin_hash", ""))[:12]

    facts = [
        f"Active mind: {mind_id} ({mind_kind}); origin hash prefix: {origin_hash or 'genesis'}.",
        f"Monolith state: {source_entries} source entries, {active_shards} active separated shard(s), "
        f"{local_entries} local entry(s) on this mind.",
        "Execution boundary: execution_allowed=False (proposal-only, human review required; $0 spend).",
    ]
    inferences: list[str] = []
    unknowns: list[str] = []

    if any(k in q for k in ("who are you", "what are you", "hydra", "monolith", "split", "shard", "merge", "rejoin", "whole mind")):
        facts.append(MONOLITH_IDENTITY)
        facts.append(
            "Split (/split) spawns a complete independent Hydra mind shard inheriting the full core, "
            "canon anchor, and checkpoint snapshot; Merge (/merge) verifies hashes, deduplicates entries, "
            "preserves shard provenance, and rejoins the shard into the One Mind Source."
        )
        inferences.append(
            "Because each broken-off shard runs the same AlphaExecutive loop and receipt journal, "
            "two or more separated minds can work in parallel and reconcile cleanly back into hydra-source."
        )
    elif any(k in q for k in ("federation", "nhcf", "codex", "division", "site", "url", "domain", "roger")):
        facts.append(
            f"NHCF is a 200-year project founded by Roger Keyserling with {len(DIVISIONS)} divisions: "
            + ", ".join(DIVISIONS) + "."
        )
        facts.append(
            "Authorized live Federation domains: " + ", ".join(FEDERATION_SITES) + "."
        )
        facts.append(
            "DIR-000 is the 95% Truth Gate standing apart; DIR-001 through DIR-073 are the directives "
            "(current assessment ledger: 28 partial, 46 unassessed, 0 certified)."
        )
        inferences.append(
            "Hydra operates as a separate-but-Federation monolithic mind anchored to the pinned manifest "
            "and sealed canon rules."
        )
    elif any(k in q for k in ("directive", "truth", "gate", "canon", "rule", "safety", "authority", "execute")):
        facts.append(
            "Hydraen core invariants: proposal-only (execution_allowed=False), no spending, no autonomous "
            "merging or deleting, tamper-evident decision receipts, and sealed 00-immutable canon untouched."
        )
        facts.append(
            "DIR-000 (95% Truth Gate) is a deliberative guide, not proven accuracy; percentages require "
            "underlying counts and claims must label Fact / Inference / Unknown."
        )
        inferences.append(
            "Any operational change proposed here must be verified independently before activation."
        )
    elif any(k in q for k in ("key", "openrouter", "provider", "model", "cost", "spend", "price", "api")):
        facts.append(
            "Current responder is hydra-local-core (zero-key built-in core, $0 spend). "
            "When OPENROUTER_API_KEY is configured in the host environment, Hydra uses OpenRouter free models "
            "first and falls back automatically to hydra-local-core on any upstream error."
        )
        inferences.append(
            "No paid API calls are made in local-core mode, keeping Hydra operational immediately."
        )
    else:
        facts.append(MONOLITH_IDENTITY)
        inferences.append(
            f"Proposal for your query ({question[:160]}): treat this as an initial structured breakdown "
            "from Hydra's deterministic core. Split a dedicated mind shard (/split) if you want an "
            "independent line of inquiry, then rejoin (/merge) to consolidate receipts into hydra-source."
        )
        unknowns.append(
            "No external LLM or live web search was invoked (provider=hydra-local-core); domain-specific "
            "facts outside the pinned NHCF/Hydra manifest remain UNKNOWN until verified with external evidence "
            "or an OpenRouter model key."
        )

    if not unknowns:
        unknowns.append(
            "Exact pinned Roger Legacy source remains UNKNOWN; no independent external corroboration "
            "was performed in this local-core session."
        )
    return facts, inferences, unknowns


class LocalCoreProvider:
    """Built-in zero-key ProposalProvider implementing the AlphaExecutive v1 contract."""

    provider_id = "hydra-local-core"
    interface_version = 1

    def __init__(self, mind_context: dict | None = None):
        self.mind_context = dict(mind_context or {})

    def propose(self, request: str, max_units: int) -> ProviderReply:
        phase, question = _extract_section(request)
        facts, inferences, unknowns = _topic_analysis(question, self.mind_context)
        mind_id = self.mind_context.get("mind_id", "hydra-source")
        mind_label = self.mind_context.get("label", "Hydra — One Mind Source")

        if phase == "calculate":
            lines = [
                f"[CALCULATE | {mind_label} ({mind_id}) | provider=hydra-local-core]",
                f"Query: {question[:240]}",
                "FACT:",
                *[f"- {f}" for f in facts],
                "INFERENCE:",
                *[f"- {i}" for i in inferences],
                "UNKNOWN:",
                *[f"- {u}" for u in unknowns],
            ]
        elif phase == "recalculate":
            lines = [
                f"[RECALCULATE | {mind_label} ({mind_id}) | Critique]",
                "- Contradiction check: All claims stay within proposal-only (execution_allowed=False) and $0 spend.",
                "- Missing evidence check: Local core has no live web access or upstream LLM weights; "
                "any claim outside the pinned NHCF manifest must stay explicitly marked UNKNOWN.",
                "- Alternative: If parallel exploration is needed, split a full Hydra mind shard via POST /split, "
                "test hypotheses independently, and verify hashes on POST /merge.",
            ]
        else:
            lines = [
                f"Hydra ({mind_label} / {mind_id}) — Proposal [provider: hydra-local-core | $0 | execution_allowed: false]",
                "",
                "FACT:",
                *[f"• {f}" for f in facts],
                "",
                "INFERENCE:",
                *[f"• {i}" for i in inferences],
                "",
                "UNKNOWN:",
                *[f"• {u}" for u in unknowns],
            ]

        text = "\n".join(lines)[:15000]
        units = max(1, min(int(max_units), len(text.split())))
        return ProviderReply(text, self.provider_id, units)
