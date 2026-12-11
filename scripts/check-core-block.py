#!/usr/bin/env python3
"""Recoalescence core-block check.

Looks in each listed fragment for a file at an agreed path (default:
FEDERATION-CORE.md) that contains the marker line
"FEDERATION-CORE-BLOCK v1". Once Roger defines the core block and that
file exists in Keywebco/nextxus-brain, the check also requires a matching
SHA-256 and exits non-zero if a checked fragment is missing the file,
lacks the marker, or does not match the hash.

Until that definition file exists, the check still runs and reports
"core block not yet defined by Roger" plus the missing list. In that
standby state it exits 0, so the weekly job does not fail against a
standard that has not been set. This script never writes a core block
and never edits another repository.

No third-party packages. Python 3 standard library only.
Public GitHub API (or raw URLs as a fallback). Optional GITHUB_TOKEN
raises the public rate limit; the default Actions token cannot read
other private repositories, and those are reported as inaccessible,
not as a failed standard.
"""
from __future__ import print_function

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

UA = "Keywebco-recoalescence-core-check/1.0"
API_VERSION = "2022-11-28"
MARKER_DEFAULT = "FEDERATION-CORE-BLOCK v1"
PATH_DEFAULT = "FEDERATION-CORE.md"
NOT_DEFINED = "core block not yet defined by Roger"


def chicago_now():
    utc = datetime.now(timezone.utc)
    if ZoneInfo is not None:
        local = utc.astimezone(ZoneInfo("America/Chicago"))
        return local.strftime("%Y-%m-%d %H:%M %Z (America/Chicago)"), utc.strftime("%Y-%m-%d %H:%M UTC")
    return utc.strftime("%Y-%m-%d %H:%M UTC"), utc.strftime("%Y-%m-%d %H:%M UTC")


def token():
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""


def headers(accept="application/vnd.github.raw+json"):
    h = {
        "Accept": accept,
        "User-Agent": UA,
        "X-GitHub-Api-Version": API_VERSION,
    }
    t = token()
    if t:
        h["Authorization"] = "Bearer " + t
    return h


def fetch_github_file(owner, repo, path, ref):
    """Return (status, body_bytes, detail). status is present, missing, inaccessible, or error."""
    api = "https://api.github.com/repos/%s/%s/contents/%s?ref=%s" % (
        owner, repo, path, ref
    )
    req = urllib.request.Request(api, headers=headers())
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
            return "present", data, "HTTP %s" % r.status
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return "missing", b"", "HTTP 404"
        if e.code in (401, 403):
            return "inaccessible", b"", "HTTP %s" % e.code
        return "error", b"", "HTTP %s" % e.code
    except Exception as e:
        # Fallback: public raw URL, no token required for public repos.
        raw = "https://raw.githubusercontent.com/%s/%s/%s/%s" % (owner, repo, ref, path)
        req2 = urllib.request.Request(raw, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req2, timeout=30) as r:
                return "present", r.read(), "raw HTTP %s" % r.status
        except urllib.error.HTTPError as e2:
            if e2.code == 404:
                return "missing", b"", "raw HTTP 404 (API: %s)" % e
            if e2.code in (401, 403):
                return "inaccessible", b"", "raw HTTP %s (API: %s)" % (e2.code, e)
            return "error", b"", "raw HTTP %s (API: %s)" % (e2.code, e)
        except Exception as e2:
            return "error", b"", "API: %s; raw: %s" % (e, e2)


def has_marker(body, marker):
    text = body.decode("utf-8", "replace")
    for line in text.splitlines():
        s = line.strip()
        if s == marker or s.startswith(marker + " ") or s.startswith(marker + "|"):
            return True
    return False


def sha256_hex(body):
    return hashlib.sha256(body).hexdigest()


def load_manifest(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def resolve_definition(manifest, repo_root):
    """The core is defined only when the canonical file exists and has the marker.

    Canonical copy is looked up first on disk (this checkout), then on GitHub
    main, so a later PR that adds the file can be tested before merge. This
    function never creates that file.
    """
    core = manifest.get("core_file") or {}
    path = core.get("path") or PATH_DEFAULT
    marker = core.get("marker") or MARKER_DEFAULT
    canon = core.get("canonical") or {}
    owner = canon.get("owner") or "Keywebco"
    repo = canon.get("repo") or "nextxus-brain"
    cpath = canon.get("path") or path
    cref = canon.get("ref") or "main"

    local = os.path.join(repo_root, cpath)
    if os.path.isfile(local):
        body = open(local, "rb").read()
        if has_marker(body, marker):
            return {
                "defined": True,
                "source": "local:%s" % cpath,
                "path": path,
                "marker": marker,
                "sha256": sha256_hex(body),
            }
        return {
            "defined": False,
            "source": "local:%s" % cpath,
            "path": path,
            "marker": marker,
            "sha256": None,
            "note": "A file exists at %s but it does not contain the marker line." % cpath,
        }

    status, body, detail = fetch_github_file(owner, repo, cpath, cref)
    if status == "present" and has_marker(body, marker):
        return {
            "defined": True,
            "source": "github:%s/%s/%s@%s" % (owner, repo, cpath, cref),
            "path": path,
            "marker": marker,
            "sha256": sha256_hex(body),
        }
    return {
        "defined": False,
        "source": "github:%s/%s/%s@%s (%s)" % (owner, repo, cpath, cref, detail),
        "path": path,
        "marker": marker,
        "sha256": None,
    }


def check_fragment(frag, path, marker, expected_sha):
    if frag.get("check") != "github":
        return {
            "id": frag.get("id"),
            "target": frag.get("id"),
            "result": "skipped",
            "detail": frag.get("skip_reason") or "not a GitHub file this check can fetch",
        }
    owner = frag["owner"]
    repo = frag["repo"]
    ref = frag.get("ref") or "main"
    target = "%s/%s@%s" % (owner, repo, ref)
    status, body, detail = fetch_github_file(owner, repo, path, ref)
    if status == "missing":
        # Without access, GitHub returns 404 for private repos, same as a
        # missing file. If the manifest marks the repo private, report it
        # as inaccessible rather than a confirmed miss.
        if frag.get("private"):
            return {
                "id": frag.get("id"),
                "target": target,
                "result": "inaccessible",
                "detail": detail + "; private repo (GitHub hides these as 404 without access); default Actions token cannot confirm whether the file is present",
            }
        return {"id": frag.get("id"), "target": target, "result": "missing", "detail": detail}
    if status == "inaccessible":
        why = detail
        if frag.get("private"):
            why += "; private repo; default Actions token cannot read other private repositories"
        return {"id": frag.get("id"), "target": target, "result": "inaccessible", "detail": why}
    if status != "present":
        return {"id": frag.get("id"), "target": target, "result": "error", "detail": detail}
    if not has_marker(body, marker):
        return {
            "id": frag.get("id"),
            "target": target,
            "result": "missing-marker",
            "detail": "file present, marker %r not found (%s)" % (marker, detail),
            "sha256": sha256_hex(body),
        }
    digest = sha256_hex(body)
    if expected_sha and digest != expected_sha:
        return {
            "id": frag.get("id"),
            "target": target,
            "result": "hash-mismatch",
            "detail": "SHA-256 %s does not match expected %s" % (digest, expected_sha),
            "sha256": digest,
        }
    return {
        "id": frag.get("id"),
        "target": target,
        "result": "ok",
        "detail": detail,
        "sha256": digest,
    }


def main(argv):
    here = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(here)
    parser = argparse.ArgumentParser(description="Check listed fragments for the recoalescence core block.")
    parser.add_argument(
        "--manifest",
        default=os.path.join(here, "recoalescence-fragments.json"),
        help="Path to the fragment list JSON",
    )
    args = parser.parse_args(argv)

    try:
        manifest = load_manifest(args.manifest)
    except Exception as e:
        print("ERROR: could not read manifest %s: %s" % (args.manifest, e), file=sys.stderr)
        return 2

    definition = resolve_definition(manifest, repo_root)
    path = definition["path"]
    marker = definition["marker"]
    expected = definition["sha256"] if definition["defined"] else None
    local, utc = chicago_now()

    print("Recoalescence core-block check")
    print("Checked: %s / %s" % (local, utc))
    print("Looking for: %s" % path)
    print("Marker: %s" % marker)
    print("")

    if definition["defined"]:
        print("STATUS: core block is defined")
        print("Source: %s" % definition["source"])
        print("Expected SHA-256: %s" % expected)
        print("A checked fragment fails if the file is missing, lacks the marker, or the hash differs.")
    else:
        print("STATUS: %s" % NOT_DEFINED)
        print("Canonical file: %s" % definition["source"])
        if definition.get("note"):
            print(definition["note"])
        print("This run is a standby report. It lists fragments that do not yet")
        print("have the file or marker. It does not fail the job, and it does")
        print("not create or distribute the core block.")
    print("")

    results = []
    for frag in manifest.get("fragments") or []:
        results.append(check_fragment(frag, path, marker, expected))

    labels = {
        "ok": "OK",
        "missing": "MISSING",
        "missing-marker": "MISSING MARKER",
        "hash-mismatch": "HASH MISMATCH",
        "inaccessible": "INACCESSIBLE",
        "error": "ERROR",
        "skipped": "SKIPPED",
    }

    print("Fragments checked (GitHub):")
    for r in results:
        if r["result"] == "skipped":
            continue
        print("- %s: %s (%s)" % (r["target"], labels.get(r["result"], r["result"]), r["detail"]))

    skipped = [r for r in results if r["result"] == "skipped"]
    if skipped:
        print("")
        print("Skipped (not a GitHub file this check can fetch):")
        for r in skipped:
            print("- %s: %s" % (r["id"], r["detail"]))

    counts = {}
    for r in results:
        counts[r["result"]] = counts.get(r["result"], 0) + 1

    missing = [r for r in results if r["result"] in ("missing", "missing-marker", "hash-mismatch")]
    print("")
    print("Missing list:")
    if not missing:
        print("- (none)")
    else:
        for r in missing:
            print("- %s: %s (%s)" % (r["target"], labels.get(r["result"], r["result"]), r["detail"]))

    print("")
    print(
        "Summary: %s present, %s missing, %s inaccessible, %s skipped, %s errors."
        % (
            counts.get("ok", 0),
            counts.get("missing", 0) + counts.get("missing-marker", 0) + counts.get("hash-mismatch", 0),
            counts.get("inaccessible", 0),
            counts.get("skipped", 0),
            counts.get("error", 0),
        )
    )

    if not definition["defined"]:
        print("Exit: 0 (standby; %s)" % NOT_DEFINED)
        return 0

    fail = bool(missing) or counts.get("error", 0) > 0
    # Inaccessible private repos are reported, but do not fail the job:
    # the default token cannot see them, and no extra secret is used.
    if fail:
        print("Exit: 1 (core is defined; one or more fragments failed)")
        return 1
    print("Exit: 0 (core is defined; checked fragments passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
