#!/usr/bin/env python3
"""Step preview before acting.

Pattern source: Skyfall (https://github.com/PycKamil/skyfall), a local-first
agent that plans on the machine, shows each proposed step, and can be set to
"Just Show Me" so the plan is displayed and nothing is performed. Planning
there does not call a hosted model API.

This module does the same for Federation agents, with plain Python only:
it builds a numbered, human-readable plan, prints it, and tells the caller
whether the action may proceed. It never calls a network service.

Preview-only (show the plan, do not act) when either environment variable is
set to 1, true, or yes:
  FEDERATION_PREVIEW_ONLY
  DROID_PREVIEW_ONLY
"""
from __future__ import annotations

import argparse
import json
import os
import sys

TRUE = {"1", "true", "yes", "on"}


def preview_only():
    for name in ("FEDERATION_PREVIEW_ONLY", "DROID_PREVIEW_ONLY"):
        if os.environ.get(name, "").strip().lower() in TRUE:
            return True
    return False


def build_plan(title, steps, preview=None):
    """Return a plan dict. Each step is a dict or a plain sentence.

    Step keys: action (required), target, writes (bool), reversible (bool), note.
    """
    if preview is None:
        preview = preview_only()
    norm = []
    for i, step in enumerate(steps, 1):
        if isinstance(step, str):
            step = {"action": step}
        action = str(step.get("action") or "").strip()
        if not action:
            raise ValueError("step %d has no action" % i)
        norm.append({
            "n": i,
            "action": action,
            "target": str(step.get("target") or "").strip(),
            "writes": bool(step.get("writes", False)),
            "reversible": bool(step.get("reversible", True)),
            "note": str(step.get("note") or "").strip(),
        })
    if not norm:
        raise ValueError("a plan needs at least one step")
    return {
        "title": str(title).strip() or "Planned action",
        "mode": "preview-only" if preview else "preview-then-act",
        "local": True,
        "paid_api": False,
        "steps": norm,
    }


def render_plan(plan):
    lines = [
        "Step preview: %s" % plan["title"],
        "Mode: %s. Local plan, no paid API." % plan["mode"],
    ]
    for s in plan["steps"]:
        bits = ["%d. %s" % (s["n"], s["action"])]
        if s["target"]:
            bits.append("target: %s" % s["target"])
        bits.append("writes" if s["writes"] else "read-only")
        if s["writes"] and not s["reversible"]:
            bits.append("not reversible")
        elif s["writes"]:
            bits.append("reversible")
        if s["note"]:
            bits.append(s["note"])
        lines.append(" — ".join(bits))
    if plan["mode"] == "preview-only":
        lines.append("Preview only: the steps above are shown and not performed.")
    else:
        lines.append("The plan above is shown before any write or action.")
    return "\n".join(lines)


def preview_before_action(title, steps, stream=None):
    """Print the plan. Return True if the caller may act, False if preview-only."""
    plan = build_plan(title, steps)
    text = render_plan(plan)
    out = stream or sys.stdout
    out.write(text + "\n")
    out.flush()
    return plan["mode"] != "preview-only"


def main(argv=None):
    p = argparse.ArgumentParser(description="Show a local step plan before acting. No paid API.")
    p.add_argument("--plan", help="JSON file: {title, steps: [...]}")
    p.add_argument("--demo", action="store_true", help="print the built-in sample plan")
    p.add_argument("--preview-only", action="store_true", help="show the plan and do not act")
    p.add_argument("--json", action="store_true", help="also print the plan as JSON")
    args = p.parse_args(argv)
    if args.preview_only:
        os.environ["FEDERATION_PREVIEW_ONLY"] = "1"
    if args.plan:
        data = json.load(open(args.plan, encoding="utf-8"))
        title, steps = data.get("title") or "Planned action", data.get("steps") or []
    elif args.demo:
        title = "Maintenance Droid draft proposal"
        steps = [
            {"action": "Check the listed paths against the sealed and protected paths", "writes": False},
            {"action": "Show this plan", "writes": False},
            {"action": "Archive any file that would be overwritten", "target": "ARCHIVE/droid/", "writes": True, "reversible": True},
            {"action": "Open a draft pull request only", "writes": True, "reversible": True, "note": "never merge"},
        ]
    else:
        p.error("pass --plan FILE or --demo")
    plan = build_plan(title, steps)
    print(render_plan(plan))
    if args.json:
        print(json.dumps(plan, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
