#!/usr/bin/env python3
"""Self-actuating verifier for the clean mind. Stdlib only.

Checks: record schema fields, duplicate IDs, index completeness,
hash drift / stale pointers for sources in this repo, seed hash,
ledger shape. Reports; never edits. Exit 1 on any failure.
Usage: python3 mind/verify.py [--report] [--root <repo-root>]
"""
import hashlib, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIND = os.path.join(ROOT, "mind")
STATUSES = {"canon", "official", "evidence", "proposal"}
ID_RE = re.compile(r"^NX-[A-Z]+-[a-z0-9-]+$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

def parse_simple_yaml(text):
    """Parse the restricted YAML subset used by mind records/index:
    nested maps by 2-space indent, scalars, inline lists, block lists of scalars."""
    root = {}
    stack = [(-1, root)]
    lines = text.splitlines()
    for raw in lines:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        while stack and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1] if stack else root
        if line.startswith("- "):
            val = scalar(line[2:].strip())
            if isinstance(parent, list):
                parent.append(val)
            continue
        if ":" not in line:
            continue
        key, _, rest = line.partition(":")
        key, rest = key.strip(), rest.strip()
        if rest == "":
            # peek: list or map decided by caller default map; index uses lists under keys
            node = {}
            if isinstance(parent, dict):
                parent[key] = node
            stack.append((indent, node))
        elif rest.startswith("["):
            if isinstance(parent, dict):
                parent[key] = [scalar(x.strip()) for x in rest.strip("[]").split(",") if x.strip()]
        else:
            if isinstance(parent, dict):
                parent[key] = scalar(rest)
    return root

def scalar(v):
    v = v.strip().strip('"').strip("'")
    if v in ("null", "~", ""):
        return None
    if v.isdigit():
        return int(v)
    return v

def load_records():
    recs, errors = {}, []
    rdir = os.path.join(MIND, "records")
    for name in sorted(os.listdir(rdir)):
        if not name.endswith(".yaml"):
            continue
        path = os.path.join(rdir, name)
        rec = parse_simple_yaml(open(path).read())
        rid = rec.get("id")
        if not rid or not ID_RE.match(str(rid)):
            errors.append(f"{name}: bad/missing id {rid!r}")
            continue
        if rid in recs:
            errors.append(f"duplicate ID {rid}")
        recs[rid] = (name, rec)
    return recs, errors

def main():
    failures, warnings = [], []
    recs, errors = load_records()
    failures += errors
    for rid, (name, rec) in recs.items():
        for field in ("kind", "title", "status", "source", "evolution", "verifier"):
            if field not in rec:
                failures.append(f"{rid}: missing {field}")
        if rec.get("status") not in STATUSES:
            failures.append(f"{rid}: bad status {rec.get('status')!r}")
        src = rec.get("source", {})
        for f in ("repo", "path", "commit", "sha256"):
            if not src.get(f):
                failures.append(f"{rid}: source missing {f}")
        if src.get("sha256") and not SHA_RE.match(str(src["sha256"])):
            failures.append(f"{rid}: sha256 malformed")
        # hash drift / stale pointer, sources in this repo only
        if src.get("repo") == "Keywebco/nextxus-brain" and src.get("path"):
            spath = os.path.join(ROOT, src["path"])
            if not os.path.exists(spath):
                failures.append(f"{rid}: stale pointer, missing {src['path']}")
            else:
                digest = hashlib.sha256(open(spath, "rb").read()).hexdigest()
                if digest != src["sha256"]:
                    failures.append(f"{rid}: HASH DRIFT {src['path']} mind={src['sha256'][:12]} actual={digest[:12]}")
        evo = rec.get("evolution", {})
        for f in ("step", "change", "reason", "actor", "date", "ledger_ref"):
            if evo.get(f) in (None, ""):
                failures.append(f"{rid}: evolution missing {f}")
    # index completeness
    index = parse_simple_yaml(open(os.path.join(MIND, "index.yaml")).read())
    indexed = set()
    for section in (index.get("sections") or {}).values():
        if isinstance(section, dict):
            for rid in section.get("records") or []:
                indexed.add(rid)
    for rid in recs:
        if rid not in indexed:
            failures.append(f"{rid}: record not in index")
    for rid in indexed:
        if rid not in recs:
            failures.append(f"index entry {rid}: no record file")
    # seed hash
    seed_path = os.path.join(MIND, "seed", "seed.yaml")
    recorded = (index.get("seed") or {}).get("sha256")
    if os.path.exists(seed_path) and recorded:
        digest = hashlib.sha256(open(seed_path, "rb").read()).hexdigest()
        if digest != recorded:
            failures.append(f"seed hash drift: index={str(recorded)[:12]} actual={digest[:12]}")
    elif not recorded:
        failures.append("index missing seed sha256")
    # ledger shape
    ldir = os.path.join(MIND, "ledger")
    for name in sorted(os.listdir(ldir)):
        if name.endswith(".jsonl"):
            for i, line in enumerate(open(os.path.join(ldir, name)), 1):
                if line.strip():
                    try:
                        entry = json.loads(line)
                        for f in ("id", "date", "change", "reason", "actor"):
                            if f not in entry:
                                failures.append(f"ledger {name}:{i} missing {f}")
                    except json.JSONDecodeError as e:
                        failures.append(f"ledger {name}:{i} invalid JSON: {e}")
    print(f"mind verify: {len(recs)} records, {len(indexed)} indexed, "
          f"{len(failures)} failures, {len(warnings)} warnings")
    for f in failures:
        print("FAIL:", f)
    for w in warnings:
        print("WARN:", w)
    if not failures:
        print("PASS: mind is consistent with its official copies.")
    return 1 if failures else 0

if __name__ == "__main__":
    sys.exit(main())
