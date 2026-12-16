#!/usr/bin/env python3
"""Seed regenerator for the clean mind. Stdlib only, self-contained.

--check          verify official-copy pointers in seed.yaml against repo root
--regrow <dir>   rebuild mind structure (index, records, ledger stub) in <dir>
Reports corruption; never guesses, never silently accepts hash mismatch.
"""
import hashlib, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

def seed_records():
    text = open(os.path.join(HERE, "seed.yaml")).read()
    recs, cur = [], None
    in_recs = False
    for line in text.splitlines():
        if line.startswith("seed_records:"):
            in_recs = True; continue
        if in_recs:
            m = re.match(r"\s+- id: (\S+)", line)
            if m:
                cur = {"id": m.group(1)}; recs.append(cur); continue
            m = re.match(r"\s+(kind|title|status|path|sha256):\s*\"?([^\"]*)\"?$", line)
            if m and cur is not None:
                cur[m.group(1)] = m.group(2)
            if line and not line.startswith(" "):
                in_recs = False
    return recs

def check(root=REPO_ROOT):
    bad = 0
    for rec in seed_records():
        path = os.path.join(root, rec["path"])
        if not os.path.exists(path):
            print(f"MISSING {rec['id']}: {rec['path']}"); bad += 1; continue
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
        if digest != rec["sha256"]:
            print(f"DRIFT {rec['id']}: seed={rec['sha256'][:12]} actual={digest[:12]}"); bad += 1
        else:
            print(f"OK {rec['id']}")
    print("seed check:", "PASS" if bad == 0 else f"{bad} corrupted/missing")
    return bad

def regrow(dest):
    bad = check()
    os.makedirs(os.path.join(dest, "records"), exist_ok=True)
    os.makedirs(os.path.join(dest, "ledger"), exist_ok=True)
    os.makedirs(os.path.join(dest, "schema"), exist_ok=True)
    for rec in seed_records():
        with open(os.path.join(dest, "records", rec["id"] + ".yaml"), "w") as f:
            f.write(f"""id: {rec['id']}
kind: {rec['kind']}
title: "{rec['title']}"
status: {rec['status']}
summary: "Regrown from seed pointer; verify before trusting."
source:
  repo: "Keywebco/nextxus-brain"
  path: "{rec['path']}"
  commit: "5281c7cb86f6ae825098aac3f39aea6e52a52d07"
  sha256: "{rec['sha256']}"
variation_notes: []
supersedes: []
superseded_by: null
evolution:
  step: 1
  change: regrow
  reason: "Regrown from seed; corruption/replacement procedure"
  actor: "seed.py"
  date: "2026-12-16"
  ledger_ref: "LEDGER-REGROW"
verifier:
  method: sha256
  last_verified: "2026-12-16"
  result: {'pass' if bad == 0 else 'drift'}
tags: [regrown]
updated: "2026-12-16"
owner: "Pontus (Regent)"
""")
    with open(os.path.join(dest, "ledger", "ledger.jsonl"), "w") as f:
        f.write('{"id": "LEDGER-REGROW", "date": "2026-12-16", "change": "regrow", '
                '"reason": "mind regrown from seed", "actor": "seed.py"}\n')
    print(f"regrown mind skeleton in {dest} ({len(seed_records())} records)")
    return bad

if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(1 if check() else 0)
    if "--regrow" in sys.argv:
        dest = sys.argv[sys.argv.index("--regrow") + 1]
        sys.exit(1 if regrow(dest) else 0)
    print(__doc__); sys.exit(2)
