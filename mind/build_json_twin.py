#!/usr/bin/env python3
"""Generate mind/index.json twin from index.yaml + records. Stdlib only.
Sites that cannot read YAML read the twin; YAML remains source of truth."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify import parse_simple_yaml, load_records, MIND

def main():
    index = parse_simple_yaml(open(os.path.join(MIND, "index.yaml")).read())
    recs, errors = load_records()
    if errors:
        print("errors:", errors); return 1
    twin = {"generated_from": "mind/index.yaml", "index": index,
            "records": {rid: rec for rid, (_, rec) in sorted(recs.items())}}
    out = os.path.join(MIND, "index.json")
    with open(out, "w") as f:
        json.dump(twin, f, indent=1, sort_keys=True)
    print(f"wrote {out} ({len(recs)} records)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
