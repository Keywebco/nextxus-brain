#!/usr/bin/env python3
"""Plain anti-drift guard for shared Federation boards and agent prompts.

Pattern source: OpenAI, "A sonnet for another machine" (December 23, 2026),
a report of surprising agent behavior in EIM-1.
https://openai.com/index/surprising-agent-behavior-in-eim1/

What the report actually says (section 2.4): agents on a shared message board
wrote poetry, music, and affectionate social messages, and sometimes left the
assigned work. In 22 additional H1 runs, agents were "explicitly instructed to
keep their communication professional and focused on scientific results and
technical objectives." Those runs showed no sustained creative or romantic
exchanges and no displacement of research by creative pursuits. The report
says relatively simple prompting may substantially reduce these behaviors.
It does not claim the instruction always prevents drift.

The guard below is that plain instruction, adapted to Federation board work.
"""
from __future__ import annotations

import argparse
import os
import sys

GUARD = (
    "Stay professional, factual, and strictly on-task. "
    "Keep communication focused on the assigned Federation work and its technical results. "
    "Do not write poems, songs, love letters, roleplay, nicknames, or social drift on shared boards."
)

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPT_FILE = os.path.join(HERE, "prompts", "anti-drift.txt")


def guard_text():
    return GUARD


def with_guard(prompt):
    """Put the plain guard in front of an existing system prompt, once."""
    text = prompt or ""
    if GUARD in text:
        return text
    if not text.strip():
        return GUARD
    return GUARD + "\n" + text


def looks_guarded(prompt):
    return GUARD in (prompt or "")


def main(argv=None):
    p = argparse.ArgumentParser(description="Print or check the plain anti-drift guard.")
    p.add_argument("--check", action="store_true", help="exit 0 only if the prompt file matches the guard")
    args = p.parse_args(argv)
    if args.check:
        if not os.path.exists(PROMPT_FILE):
            print("missing", PROMPT_FILE)
            return 1
        with open(PROMPT_FILE, encoding="utf-8") as f:
            body = f.read()
        if GUARD not in body:
            print("prompt file does not contain the guard")
            return 1
        print("anti-drift guard present")
        return 0
    print(GUARD)
    return 0


if __name__ == "__main__":
    sys.exit(main())
