#!/usr/bin/env python3
"""Generate mind/index.json twin from index.yaml + records. Stdlib only.
Sites that cannot read YAML read the twin; YAML remains source of truth.
Usage: python3 mind/build_json_twin.py [--mind <mind-dir>]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify import parse_simple_yaml, load_records


def build_twin(mind):
    index = parse_simple_yaml(open(os.path.join(mind, "index.yaml"),
                                   encoding="utf-8").read())
    failures = []
    recs = load_records(mind, failures)
    if failures:
        raise SystemExit(f"errors: {failures}")
    return {"generated_from": "mind/index.yaml", "index": index,
            "records": {rid: rec for rid, (_, rec) in sorted(recs.items())}}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    mind = os.path.dirname(os.path.abspath(__file__))
    if "--mind" in argv:
        mind = os.path.abspath(argv[argv.index("--mind") + 1])
    twin = build_twin(mind)
    out = os.path.join(mind, "index.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(twin, f, indent=1, sort_keys=True)
        f.write("\n")
    print(f"wrote {out} ({len(twin['records'])} records)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
