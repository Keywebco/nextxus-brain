#!/usr/bin/env python3
"""Decision forecasts and a blind second check.

Pattern source: "Decision Assistants" (alphaXiv 2612.decision-assistants,
submitted 22 Dec 2026). https://www.alphaxiv.org/abs/2612.decision-assistants

The paper trains models to predict the consequences of an action in free-form
language. Those predictions are long and not formally checkable, so a reader
model uses only the long-form prediction to answer verifiable forecasting
questions. That reader outcome grounds the check in what the forecast itself
supports. The paper calls this Reader Outcome Rewards. It does not use the
word "blind"; the blind part here is the Federation adaptation: the second
checker is not shown the builder's identity, preference, or private rationale.

Federation fit (Roger, 2026-12-06): one AI builds, a different AI reviews.
The builder writes option forecasts with likelihoods. The advisor receives
only the blind view.

This CLI is local and deterministic. It does not call a model or a paid API.
A later advisor model can be given the blind packet this tool writes.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HIDDEN_KEYS = {
    "builder",
    "builder_rationale",
    "rationale",
    "preferred_option",
    "preference",
    "private_notes",
    "hidden_bias",
    "author",
}


def _hidden(key):
    k = str(key).lower()
    return k in HIDDEN_KEYS or k.startswith("hidden_") or k.startswith("private_")


def _likelihood(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("likelihood must be a number")
    v = float(value)
    if v > 1 and v <= 100:
        v = v / 100.0
    if v < 0 or v > 1:
        raise ValueError("likelihood out of range: %s" % value)
    return v


def blind_view(packet):
    """Return only what the second checker may see."""
    if not isinstance(packet, dict):
        raise ValueError("packet must be an object")
    options = []
    for opt in packet.get("options") or []:
        if not isinstance(opt, dict):
            raise ValueError("each option must be an object")
        likes = []
        for item in opt.get("likelihoods") or []:
            if not isinstance(item, dict):
                raise ValueError("each likelihood must be an object")
            likes.append({
                "outcome": str(item.get("outcome") or "").strip(),
                "likelihood": item.get("likelihood"),
            })
        options.append({
            "id": str(opt.get("id") or "").strip(),
            "option": str(opt.get("option") or "").strip(),
            "forecast": str(opt.get("forecast") or "").strip(),
            "likelihoods": likes,
        })
    questions = []
    for q in packet.get("check_questions") or []:
        if isinstance(q, str):
            questions.append({"id": "", "question": q.strip()})
        elif isinstance(q, dict):
            questions.append({
                "id": str(q.get("id") or "").strip(),
                "question": str(q.get("question") or "").strip(),
            })
    return {
        "decision": str(packet.get("decision") or "").strip(),
        "options": options,
        "check_questions": questions,
        "blind": True,
        "withheld": "builder identity, preference, and private rationale",
    }


def _visible_strings(view):
    found = set()

    def walk(obj):
        if isinstance(obj, dict):
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)
        elif isinstance(obj, str) and obj.strip():
            found.add(obj.strip().lower())

    walk(view)
    return found


def leaked_fields(packet, view):
    """Hidden field names that survived into the blind view.

    A hidden value is a leak only when that text is not already a legitimate
    visible field, such as an option id that happens to match a preference.
    """
    leaks = []
    blob_keys = json.dumps(view, ensure_ascii=False)
    visible = _visible_strings(view)

    def walk(obj, path):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if _hidden(k):
                    if ('"%s"' % k) in blob_keys:
                        leaks.append(path + k)
                    elif isinstance(v, str) and v.strip() and v.strip().lower() in json.dumps(view, ensure_ascii=False).lower():
                        if v.strip().lower() not in visible:
                            leaks.append(path + k)
                else:
                    walk(v, path + str(k) + ".")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                walk(v, path + str(i) + ".")

    walk(packet, "")
    return leaks


def check_blind(view):
    """Local reader check: can the forecast be used, judged from the blind view only."""
    issues = []
    if not view.get("decision"):
        issues.append("decision is empty")
    options = view.get("options") or []
    if len(options) < 2:
        issues.append("need at least two options to compare")
    seen = set()
    option_reports = []
    for opt in options:
        oid = opt.get("id") or "(no id)"
        own = []
        if not opt.get("id"):
            own.append("option has no id")
        elif opt["id"] in seen:
            own.append("duplicate option id")
        seen.add(opt.get("id"))
        if not opt.get("option"):
            own.append("option text is empty")
        if len(opt.get("forecast") or "") < 20:
            own.append("forecast is missing or too short to say where the option leads")
        likes = opt.get("likelihoods") or []
        total = 0.0
        if not likes:
            own.append("no likelihoods")
        for item in likes:
            if not item.get("outcome"):
                own.append("a likelihood has no outcome")
            try:
                total += _likelihood(item.get("likelihood"))
            except ValueError as e:
                own.append(str(e))
        if likes and abs(total - 1.0) > 0.05:
            own.append("likelihoods sum to %.2f, not about 1" % total)
        option_reports.append({
            "id": oid,
            "usable": not own,
            "likelihood_sum": round(total, 4),
            "issues": own,
        })
        issues.extend("%s: %s" % (oid, x) for x in own)
    answers = []
    forecasts = " ".join((o.get("forecast") or "") + " " + " ".join(
        str(x.get("outcome") or "") for x in (o.get("likelihoods") or [])
    ) for o in options).lower()
    for q in view.get("check_questions") or []:
        question = q.get("question") or ""
        answers.append({
            "id": q.get("id") or "",
            "question": question,
            "answerable_from_forecast": bool(question) and bool(forecasts.strip()),
        })
    return {
        "blind": True,
        "verdict": "usable" if not issues else "not_usable",
        "issues": issues,
        "options": option_reports,
        "reader_questions": answers,
    }


def verifier_prompt(view):
    """Prompt for a second AI. Contains the blind view only."""
    return (
        "You are the ADVISOR checking a decision forecast. You did not write it.\n"
        "You see only the forecast below. You are not shown who wrote it, which option they prefer, or their private rationale.\n"
        "For each option, say where the forecast says that option leads, and whether the stated likelihoods are clear.\n"
        "Answer each check question using only the forecast. If the forecast does not support an answer, say so.\n"
        "Stay professional, factual, and strictly on-task.\n\n"
        + json.dumps(view, indent=2, ensure_ascii=False)
    )


def run_packet(packet):
    view = blind_view(packet)
    leaks = leaked_fields(packet, view)
    result = check_blind(view)
    if leaks:
        result["verdict"] = "not_usable"
        result["issues"] = list(result["issues"]) + ["blind view leaked: " + ", ".join(leaks)]
    result["leaks"] = leaks
    return view, result


def main(argv=None):
    p = argparse.ArgumentParser(description="Blind-check a decision forecast locally. No paid API.")
    p.add_argument("packet", help="JSON file written by the builder")
    p.add_argument("--dry-run", action="store_true", help="check locally and write nothing except stdout")
    p.add_argument("--write-blind", help="write the blind view JSON to this path")
    p.add_argument("--prompt", action="store_true", help="print the second-AI prompt")
    args = p.parse_args(argv)
    packet = json.load(open(args.packet, encoding="utf-8"))
    view, result = run_packet(packet)
    print(json.dumps({"blind_view": view, "check": result}, indent=2, ensure_ascii=False))
    if args.prompt:
        print("\n--- verifier prompt ---")
        print(verifier_prompt(view))
    if args.write_blind and not args.dry_run:
        os.makedirs(os.path.dirname(os.path.abspath(args.write_blind)) or ".", exist_ok=True)
        with open(args.write_blind, "w", encoding="utf-8") as f:
            json.dump(view, f, indent=2, ensure_ascii=False)
            f.write("\n")
    return 0 if result["verdict"] == "usable" else 2


if __name__ == "__main__":
    sys.exit(main())
