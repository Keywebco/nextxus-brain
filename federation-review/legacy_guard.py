#!/usr/bin/env python3
"""Legacy-link guard (Evolution Engine proposal EE-2026-12-07-001).

Fails when a change ADDS a legacy Federation address:
  - unhyphenated nextxus.* domains (with or without https://)
  - next-xus.com (not used per Roger's ruling)
  - Emergent hosts (emergentagent.com, emergent.host, emergent.sh)
  - onrender.com hosts that are not one of the allowed API backends
Only Federation site addresses are next-xus.net, next-xus.org, next-xus.info, next-xus.biz.

Modes:
  legacy_guard.py --base origin/main        scan lines added since the merge base (CI use)
  legacy_guard.py --tree [PATH]             scan every file in the tree (audit use)
Escape hatch for a deliberate historical mention: put the word  legacy-ok  on the same line.
Blog posts already published are never edited; keep their dirs in exempt_paths.
Exit code 1 when anything is found.
"""
import argparse, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = json.load(open(os.path.join(HERE, "config.json")))
EXEMPT = [re.compile(p) for p in CONFIG.get("legacy_guard_exempt_paths", [])]
ALLOWED_ONRENDER = CONFIG.get("allowed_onrender_apis", [])

LEGACY = re.compile(
    r"(?<![A-Za-z0-9.\-_])(?:www\.)?nextxus\.(?:online|studio|tech|org|help|space|net|info|com|digital|one|biz)\b"
    r"|(?<![A-Za-z0-9.\-_])next-xus\.com\b"
    r"|[A-Za-z0-9\-]+\.(?:preview\.)?emergentagent\.com\b|[A-Za-z0-9\-]+\.emergent\.(?:host|sh)\b|\bemergentagent\.com\b",
    re.I,
)
ONRENDER = re.compile(r"[A-Za-z0-9\-]+\.onrender\.com", re.I)
BINARY_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp3", ".mp4", ".mov", ".pdf", ".ico", ".woff", ".woff2", ".zip")


def exempt(path):
    return path.lower().endswith(BINARY_EXT) or any(p.search(path) for p in EXEMPT)


def scan_line(line):
    if "legacy-ok" in line:
        return []
    hits = [m.group(0) for m in LEGACY.finditer(line)]
    for m in ONRENDER.finditer(line):
        if not any(ok in m.group(0) for ok in ALLOWED_ONRENDER):
            hits.append(m.group(0))
    return hits


def diff_lines(base):
    out = subprocess.run(["git", "diff", "--unified=0", "--no-color", f"{base}...HEAD"],
                         capture_output=True, text=True, check=True).stdout
    path, ln = None, 0
    for raw in out.splitlines():
        if raw.startswith("+++ "):
            path = raw[6:] if raw.startswith("+++ b/") else None
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            ln = int(m.group(1)) if m else 0
        elif raw.startswith("+") and path:
            yield path, ln, raw[1:]
            ln += 1


def tree_lines(root):
    for d, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in (".git", "node_modules")]
        for f in fs:
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root)
            if exempt(rel):
                continue
            try:
                with open(p, encoding="utf-8") as fh:
                    for i, line in enumerate(fh, 1):
                        yield rel, i, line.rstrip("\n")
            except (UnicodeDecodeError, OSError):
                continue


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", help="git ref to diff against (scan added lines only)")
    ap.add_argument("--tree", nargs="?", const=".", help="scan a whole tree")
    a = ap.parse_args()
    if not a.base and a.tree is None:
        ap.error("give --base REF or --tree [PATH]")
    src = diff_lines(a.base) if a.base else tree_lines(a.tree)
    found = []
    for path, ln, line in src:
        if exempt(path):
            continue
        for h in scan_line(line):
            found.append((path, ln, h))
    for path, ln, h in found:
        print(f"::error file={path},line={ln}::legacy address '{h}'. Use the matching page on next-xus.net, .org, .info or .biz (or add 'legacy-ok' on the line for a deliberate historical note).")
    print(f"legacy-link guard: {len(found)} problem(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
