#!/usr/bin/env python3
"""Verifier for the clean mind. Stdlib only. Report-only: never edits.

AUTOMATION STATUS (honest label): MANUAL verifier with a workflow
template at mind/ci/mind-verify.workflow.yml. NOT self-actuating until
that template is installed at .github/workflows/mind-verify.yml by
someone with workflows permission and demonstrated on PR/push/schedule.

Checks (any failure exits 1 with a specific diagnosis):
- constrained YAML grammar: tabs, anchors, aliases, tags, block
  scalars, flow maps, duplicate keys, bad indentation are REJECTED,
  never silently mis-parsed;
- full record schema: closed key set, required keys, types, enums
  (kind/status/evolution.change/verifier.method/verifier.result),
  id pattern + filename match, real calendar dates;
- provenance: repo/path shape, pinned commit 40-hex and not an
  all-same-char placeholder, url matches repo/commit/path, sha256
  matches working-tree bytes, and in a git checkout the pinned commit
  must exist and its blob must hash to the recorded sha256
  (--require-git makes a missing git check a failure; CI uses it with
  fetch-depth: 0). Offline limit: without git a well-formed but
  nonexistent commit cannot be detected; that prints UNVERIFIED-PIN,
  never a silent pass;
- evolution.ledger_ref resolves to an entry listing the record;
  supersedes/superseded_by resolve;
- index completeness both directions, exactly one section per record,
  section matches kind, seed.yaml/seed.py hashes match index, ledger
  checkpoint (count + head hash) matches, CI claim matches reality;
- ledger integrity: seq 1..n, id LEDGER-<seq>, prev_hash chain,
  entry_hash over canonical JSON, dates non-decreasing, record refs
  resolve. Deletion/rewrite/reorder/forgery breaks chain/checkpoint.
  Limit: coordinated rewrite of ledger+index+seed together is not
  detectable inside the branch alone; --anchor-file <checkpoint.yaml>
  checks the anchored ledger prefix against an external checkpoint
  (Keywebco/nextxus-archives mind-anchor/, append-only checkpoints).
  Entries after the checkpoint are anchored at the next checkpoint;
- seed fidelity: seed.yaml embedded records/index/ledger match the
  live mind (ledger exact prefix; regrow may append), seed.py embedded
  templates hash-match live README/schema/verifier/twin/CI template,
  so regrowth cannot silently lose history or restore stale code.

Usage: python3 mind/verify.py [--report] [--root <repo-root>]
       [--mind <mind-dir>] [--require-git] [--anchor-file <yaml>]
"""
import ast, base64, datetime, hashlib, json, os, re, subprocess, sys, zlib

STATUSES = {"canon", "official", "evidence", "proposal"}
KINDS = {"directives", "rules", "status", "products", "library", "system", "evidence"}
KIND_SECTION = {"directives": "canon", "rules": "rules", "status": "status",
                "products": "products", "library": "library",
                "system": "system", "evidence": "evidence"}
CHANGES = {"create", "amend", "supersede", "retire", "regrow"}
VERIFIER_METHODS = {"sha256", "seal", "manual", "ci"}
VERIFIER_RESULTS = {"pass", "drift", "missing", "unchecked"}
ID_RE = re.compile(r"^NX-[A-Z]+-[a-z0-9][a-z0-9-]*$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
GENESIS = "0" * 64
RECORD_KEYS = {"id", "kind", "title", "status", "summary", "source",
               "variation_notes", "supersedes", "superseded_by",
               "evolution", "verifier", "tags", "updated", "owner"}
RECORD_REQUIRED = {"id", "kind", "title", "status", "source", "evolution", "verifier"}
TEMPLATE_PATHS = ["README.md", "schema/record.schema.yaml", "verify.py",
                  "build_json_twin.py", "ci/mind-verify.workflow.yml",
                  "tests/test_mind.py"]


class YamlError(Exception):
    pass


def _scalar(v, lineno):
    v = v.strip()
    if v == "":
        raise YamlError(f"line {lineno}: empty scalar")
    if v[0] in "&*!|>{}":
        raise YamlError(f"line {lineno}: YAML outside constrained grammar: {v[:20]!r}")
    if v.startswith('"'):
        try:
            out = json.loads(v)
        except Exception:
            raise YamlError(f"line {lineno}: bad double-quoted scalar {v[:40]!r}")
        if not isinstance(out, str):
            raise YamlError(f"line {lineno}: bad scalar {v[:40]!r}")
        return out
    if v.startswith("'"):
        if len(v) < 2 or not v.endswith("'"):
            raise YamlError(f"line {lineno}: bad single-quoted scalar")
        return v[1:-1].replace("''", "'")
    if ": " in v or v.endswith(":"):
        raise YamlError(f"line {lineno}: unquoted scalar containing ': ' must be quoted")
    if v in ("null", "~"):
        return None
    if v in ("true", "false"):
        return v == "true"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    return v


def _inline_list(v, lineno):
    if not v.endswith("]"):
        raise YamlError(f"line {lineno}: unterminated inline list")
    inner = v[1:-1].strip()
    if not inner:
        return []
    parts, cur, inq = [], "", False
    for ch in inner:
        if ch == '"':
            inq = not inq
        if ch == "," and not inq:
            parts.append(cur); cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [_scalar(p, lineno) for p in parts]


def parse_simple_yaml(text):
    """Parse the constrained YAML subset used by the mind, or raise YamlError.

    Grammar: 2-space-indented maps, block lists of scalars or maps,
    inline lists, quoted/bare scalars, ints, null, booleans, comments.
    Everything else is rejected loudly (see module docstring).
    """
    lines = []
    for i, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw:
            raise YamlError(f"line {i}: tab outside constrained grammar")
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if indent % 2:
            raise YamlError(f"line {i}: indent {indent} is not a multiple of 2")
        lines.append((indent, stripped, i))
    pos = [0]

    def peek():
        return lines[pos[0]] if pos[0] < len(lines) else None

    def parse_block(indent):
        first = peek()
        if first is None or first[0] < indent:
            return None
        if first[0] != indent:
            raise YamlError(f"line {first[2]}: unexpected indent {first[0]}, expected {indent}")
        if first[1] == "-" or first[1].startswith("- "):
            return parse_list(indent)
        return parse_map(indent)

    def parse_list(indent):
        out = []
        while True:
            cur = peek()
            if cur is None or cur[0] != indent or not (cur[1] == "-" or cur[1].startswith("- ")):
                break
            content, lineno = cur[1][1:].strip(), cur[2]
            pos[0] += 1
            if content == "":
                out.append(parse_block(indent + 2))
            elif re.match(r"^[A-Za-z0-9_]+:(\s|$)", content):
                item = {}
                _map_entry(item, content, indent + 2, lineno)
                nxt = peek()
                if nxt is not None and nxt[0] == indent + 2 and not nxt[1].startswith("- "):
                    for k, v in parse_map(indent + 2).items():
                        if k in item:
                            raise YamlError(f"line {lineno}: duplicate key {k!r}")
                        item[k] = v
                out.append(item)
            else:
                out.append(_scalar(content, lineno))
        return out

    def _map_entry(out, content, indent, lineno):
        m = re.match(r"^([A-Za-z0-9_]+):(?:\s+(.*))?$", content)
        if not m:
            raise YamlError(f"line {lineno}: not a 'key: value' line: {content[:60]!r}")
        key, rest = m.group(1), m.group(2)
        if key in out:
            raise YamlError(f"line {lineno}: duplicate key {key!r}")
        if rest is None or rest == "":
            nxt = peek()
            if nxt is not None and nxt[0] == indent:
                out[key] = parse_block(indent)
            elif nxt is not None and nxt[0] > indent:
                raise YamlError(f"line {nxt[2]}: unexpected indent {nxt[0]} under {key!r}")
            else:
                out[key] = None
        elif rest.startswith("["):
            out[key] = _inline_list(rest, lineno)
        elif rest.startswith("{"):
            raise YamlError(f"line {lineno}: flow maps outside constrained grammar")
        else:
            out[key] = _scalar(rest, lineno)

    def parse_map(indent):
        out = {}
        while True:
            cur = peek()
            if cur is None or cur[0] != indent or cur[1].startswith("- "):
                break
            pos[0] += 1
            _map_entry(out, cur[1], indent + 2, cur[2])
        return out

    if not lines:
        return {}
    result = parse_block(lines[0][0])
    if pos[0] != len(lines):
        raise YamlError(f"line {lines[pos[0]][2]}: trailing content outside grammar")
    if not isinstance(result, dict):
        raise YamlError("top level must be a map")
    return result


def _is_date(v):
    if not isinstance(v, str) or not DATE_RE.match(v):
        return False
    try:
        datetime.date.fromisoformat(v)
        return True
    except ValueError:
        return False


def ledger_entry_hash(entry):
    body = {k: v for k, v in entry.items() if k != "entry_hash"}
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def load_yaml_file(path, failures, label):
    try:
        with open(path, encoding="utf-8") as f:
            return parse_simple_yaml(f.read())
    except FileNotFoundError:
        failures.append(f"{label}: missing file {path}")
    except YamlError as e:
        failures.append(f"{label}: YAML rejected: {e}")
    except OSError as e:
        failures.append(f"{label}: unreadable: {e}")
    return None


def load_records(mind, failures):
    recs = {}
    rdir = os.path.join(mind, "records")
    if not os.path.isdir(rdir):
        failures.append("records/: missing directory")
        return recs
    for name in sorted(os.listdir(rdir)):
        if not name.endswith(".yaml"):
            failures.append(f"records/{name}: non-YAML file in records/")
            continue
        rec = load_yaml_file(os.path.join(rdir, name), failures, f"records/{name}")
        if rec is None:
            continue
        rid = rec.get("id")
        if not isinstance(rid, str) or not ID_RE.match(rid):
            failures.append(f"records/{name}: bad/missing id {rid!r}")
            continue
        if name != rid + ".yaml":
            failures.append(f"records/{name}: filename does not match id {rid}")
        if rid in recs:
            failures.append(f"duplicate ID {rid}")
        recs[rid] = (name, rec)
    return recs


def load_ledger(mind, failures):
    path = os.path.join(mind, "ledger", "ledger.jsonl")
    entries = []
    if not os.path.isfile(path):
        failures.append("ledger/ledger.jsonl: missing")
        return entries
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                failures.append(f"ledger line {i}: blank line")
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError as e:
                failures.append(f"ledger line {i}: invalid JSON: {e}")
                continue
            if not isinstance(entry, dict):
                failures.append(f"ledger line {i}: entry is not an object")
                continue
            entries.append(entry)
    prev_hash, prev_date = GENESIS, None
    for idx, e in enumerate(entries, 1):
        tag = f"ledger entry {idx} ({e.get('id')!r})"
        for f in ("seq", "id", "date", "change", "reason", "actor",
                  "records", "prev_hash", "entry_hash"):
            if f not in e:
                failures.append(f"{tag}: missing {f}")
        if e.get("seq") != idx:
            failures.append(f"{tag}: seq {e.get('seq')!r} != position {idx} "
                            "(deletion/reorder breaks seq)")
        if e.get("id") != f"LEDGER-{idx:04d}":
            failures.append(f"{tag}: id does not match seq (expected LEDGER-{idx:04d})")
        if e.get("change") not in CHANGES:
            failures.append(f"{tag}: bad change {e.get('change')!r}")
        if not _is_date(e.get("date")):
            failures.append(f"{tag}: bad date {e.get('date')!r}")
        elif prev_date and e["date"] < prev_date:
            failures.append(f"{tag}: date goes backwards ({e['date']} < {prev_date})")
        else:
            prev_date = e.get("date")
        if not isinstance(e.get("records"), list) or not all(
                isinstance(r, str) for r in e.get("records", [])):
            failures.append(f"{tag}: records must be a list of record ids")
        if e.get("prev_hash") != prev_hash:
            failures.append(f"{tag}: prev_hash chain broken "
                            "(deletion/rewrite/reorder/forgery)")
        if isinstance(e.get("entry_hash"), str):
            if ledger_entry_hash(e) != e["entry_hash"]:
                failures.append(f"{tag}: entry_hash mismatch (entry rewritten/forged)")
            prev_hash = e["entry_hash"]
        else:
            failures.append(f"{tag}: entry_hash missing/not a string")
        if "seed_sha256" in e and not SHA_RE.match(str(e["seed_sha256"])):
            failures.append(f"{tag}: seed_sha256 malformed")
        if "source_commit" in e and not COMMIT_RE.match(str(e["source_commit"])):
            failures.append(f"{tag}: source_commit malformed")
    if not entries:
        failures.append("ledger: empty (creation entry missing)")
    return entries


def git_blob_sha256(root, commit, path):
    """Return (status, digest): ok/missing-commit/missing-blob/no-git."""
    try:
        r = subprocess.run(["git", "-C", root, "cat-file", "-e", commit + "^{commit}"],
                           capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return "no-git", None
    if r.returncode != 0:
        r2 = subprocess.run(["git", "-C", root, "rev-parse", "--git-dir"],
                            capture_output=True, timeout=30)
        return ("missing-commit" if r2.returncode == 0 else "no-git"), None
    r = subprocess.run(["git", "-C", root, "show", f"{commit}:{path}"],
                       capture_output=True, timeout=30)
    if r.returncode != 0:
        return "missing-blob", None
    return "ok", hashlib.sha256(r.stdout).hexdigest()


def check_record(rid, rec, ctx, failures, warnings):
    def fail(msg):
        failures.append(f"{rid}: {msg}")
    unknown = set(rec) - RECORD_KEYS
    if unknown:
        fail(f"unknown keys {sorted(unknown)} (schema is closed)")
    for f in sorted(RECORD_REQUIRED - set(rec)):
        fail(f"missing required {f}")
    if rec.get("kind") not in KINDS:
        fail(f"bad kind {rec.get('kind')!r} (enum {sorted(KINDS)})")
    if rec.get("status") not in STATUSES:
        fail(f"bad status {rec.get('status')!r}")
    for f in ("title", "summary", "owner"):
        if f in rec and not (isinstance(rec[f], str) and rec[f].strip()):
            fail(f"{f} must be a non-empty string")
    if "updated" in rec and not _is_date(rec["updated"]):
        fail(f"updated is not a real YYYY-MM-DD date: {rec['updated']!r}")
    if "tags" in rec and not (isinstance(rec["tags"], list) and
                              all(isinstance(t, str) for t in rec["tags"])):
        fail("tags must be a list of strings")
    vn = rec.get("variation_notes", [])
    if not isinstance(vn, list):
        fail("variation_notes must be a list")
    else:
        for item in vn:
            if not isinstance(item, dict) or set(item) - {"noted", "against", "resolution"} \
                    or not {"noted", "resolution"} <= set(item):
                fail(f"variation_notes item must have noted/resolution (+against): {item!r}")
    v = rec.get("supersedes", [])
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        fail("supersedes must be a list of record ids")
    else:
        for x in v:
            if x == rid:
                fail("supersedes contains itself")
            elif x not in ctx["recs"]:
                fail(f"supersedes references nonexistent record {x}")
    sb = rec.get("superseded_by")
    if sb is not None and sb not in ctx["recs"]:
        fail(f"superseded_by references nonexistent record {sb!r}")

    src = rec.get("source")
    if not isinstance(src, dict):
        fail("source must be a map"); src = {}
    if set(src) - {"repo", "path", "commit", "sha256", "url"}:
        fail("source unknown keys")
    for f in ("repo", "path", "commit", "sha256"):
        if not isinstance(src.get(f), str) or not src[f]:
            fail(f"source.{f} missing/not a string")
    repo, path, commit, sha = src.get("repo"), src.get("path"), src.get("commit"), src.get("sha256")
    if isinstance(repo, str) and not REPO_RE.match(repo):
        fail(f"source.repo malformed: {repo!r}")
    if isinstance(path, str) and (path.startswith("/") or ".." in path.split("/")):
        fail(f"source.path must be repo-relative without '..': {path!r}")
    if isinstance(sha, str) and not SHA_RE.match(sha):
        fail("source.sha256 malformed (64 lowercase hex)")
    if isinstance(commit, str):
        if not COMMIT_RE.match(commit):
            fail(f"source.commit malformed (40 lowercase hex): {commit!r}")
        elif len(set(commit)) == 1:
            fail(f"source.commit {commit[:12]}... is an obvious placeholder, "
                 "not a real pinned commit")
    if "url" in src and all(isinstance(x, str) for x in (repo, path, commit)):
        expect = f"https://github.com/{repo}/blob/{commit}/{path}"
        if src["url"] != expect:
            fail(f"source.url does not match repo/commit/path (expected {expect})")
    if repo == ctx["home_repo"] and isinstance(path, str) and isinstance(sha, str):
        spath = os.path.join(ctx["root"], path)
        if not os.path.isfile(spath):
            fail(f"stale pointer, missing source file {path}")
        else:
            with open(spath, "rb") as fh:
                digest = hashlib.sha256(fh.read()).hexdigest()
            if digest != sha:
                fail(f"HASH DRIFT {path} mind={sha[:12]} actual={digest[:12]}")
        if isinstance(commit, str) and COMMIT_RE.match(commit) and len(set(commit)) > 1:
            status, digest = git_blob_sha256(ctx["root"], commit, path)
            if status == "missing-commit":
                fail(f"pinned commit {commit[:12]}... does not exist in this repo")
            elif status == "missing-blob":
                fail(f"pinned commit {commit[:12]}... has no blob at {path}")
            elif status == "ok" and digest != sha:
                fail(f"pinned blob hash mismatch at {commit[:12]}...:{path} "
                     f"mind={sha[:12]} blob={digest[:12]}")
            elif status == "no-git":
                msg = (f"{rid}: UNVERIFIED-PIN commit {commit[:12]}... existence "
                       "not checked (no git checkout); offline limit")
                (failures if ctx["require_git"] else warnings).append(msg)

    evo = rec.get("evolution")
    if not isinstance(evo, dict):
        fail("evolution must be a map"); evo = {}
    if set(evo) - {"step", "change", "reason", "actor", "date", "ledger_ref"}:
        fail("evolution unknown keys")
    if not isinstance(evo.get("step"), int) or isinstance(evo.get("step"), bool) \
            or evo.get("step", 0) < 1:
        fail(f"evolution.step must be integer >= 1: {evo.get('step')!r}")
    if evo.get("change") not in CHANGES:
        fail(f"evolution.change bad enum {evo.get('change')!r}")
    for f in ("reason", "actor"):
        if not (isinstance(evo.get(f), str) and evo[f].strip()):
            fail(f"evolution.{f} must be a non-empty string")
    if not _is_date(evo.get("date")):
        fail(f"evolution.date not a real date: {evo.get('date')!r}")
    ref = evo.get("ledger_ref")
    entry = ctx["ledger_by_id"].get(ref)
    if entry is None:
        fail(f"evolution.ledger_ref {ref!r} does not exist in ledger")
    elif rid not in entry.get("records", []):
        fail(f"ledger entry {ref} does not list this record")

    ver = rec.get("verifier")
    if not isinstance(ver, dict):
        fail("verifier must be a map"); ver = {}
    if set(ver) - {"method", "last_verified", "result", "next_due"}:
        fail("verifier unknown keys")
    if ver.get("method") not in VERIFIER_METHODS:
        fail(f"verifier.method bad enum {ver.get('method')!r}")
    if ver.get("result") not in VERIFIER_RESULTS:
        fail(f"verifier.result bad enum {ver.get('result')!r} "
             f"(allowed {sorted(VERIFIER_RESULTS)})")
    elif ver["result"] != "pass":
        fail(f"verifier.result is {ver['result']!r}, not pass: record not verified")
    if not _is_date(ver.get("last_verified")):
        fail(f"verifier.last_verified not a real date: {ver.get('last_verified')!r}")
    if "next_due" in ver and not _is_date(ver["next_due"]):
        fail("verifier.next_due not a real date")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    require_git = "--require-git" in argv
    root = mind = anchor_file = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--report", "--require-git"):
            i += 1
        elif a == "--root" and i + 1 < len(argv):
            root = os.path.abspath(argv[i + 1]); i += 2
        elif a == "--mind" and i + 1 < len(argv):
            mind = os.path.abspath(argv[i + 1]); i += 2
        elif a == "--anchor-file" and i + 1 < len(argv):
            anchor_file = os.path.abspath(argv[i + 1]); i += 2
        else:
            print(f"unknown argument: {a}")
            return 2
    if mind is None:
        mind = os.path.join(root, "mind") if root else os.path.dirname(os.path.abspath(__file__))
    if root is None:
        root = os.path.dirname(mind)
    failures, warnings = [], []

    index = load_yaml_file(os.path.join(mind, "index.yaml"), failures, "index.yaml") or {}
    mind_meta = index.get("mind") or {}
    home_repo = mind_meta.get("home_repo", "Keywebco/nextxus-brain")
    if mind_meta.get("schema_version") != 1:
        failures.append(f"index mind.schema_version != 1: {mind_meta.get('schema_version')!r}")
    if not _is_date(mind_meta.get("created")):
        failures.append("index mind.created not a real date")

    recs = load_records(mind, failures)
    ledger = load_ledger(mind, failures)
    ledger_by_id = {e.get("id"): e for e in ledger}
    for e in ledger:
        for rid in e.get("records", []):
            if rid not in recs:
                failures.append(f"ledger {e.get('id')}: references nonexistent record {rid}")
    ctx = {"recs": recs, "ledger_by_id": ledger_by_id, "root": root,
           "home_repo": home_repo, "require_git": require_git}
    for rid, (_name, rec) in sorted(recs.items()):
        check_record(rid, rec, ctx, failures, warnings)

    sections = index.get("sections") or {}
    if not isinstance(sections, dict) or not sections:
        failures.append("index sections missing"); sections = {}
    indexed = {}
    for section, body in sections.items():
        ids = (body or {}).get("records") if isinstance(body, dict) else None
        if not isinstance(ids, list):
            failures.append(f"index section {section}: records must be a list")
            continue
        for rid in ids:
            if rid in indexed:
                failures.append(f"index: {rid} in two sections ({indexed[rid]}, {section})")
            indexed[rid] = section
            if rid not in recs:
                failures.append(f"index entry {rid}: no record file")
    for rid, (_n, rec) in recs.items():
        if rid not in indexed:
            failures.append(f"{rid}: record not in index")
        elif KIND_SECTION.get(rec.get("kind")) != indexed[rid]:
            failures.append(f"{rid}: kind {rec.get('kind')} belongs in section "
                            f"{KIND_SECTION.get(rec.get('kind'))}, indexed under {indexed[rid]}")

    led_meta = index.get("ledger") or {}
    head = ledger[-1]["entry_hash"] if ledger else None
    if led_meta.get("entries") != len(ledger):
        failures.append(f"index ledger checkpoint entries={led_meta.get('entries')!r} "
                        f"!= ledger length {len(ledger)} (deletion/truncation?)")
    if led_meta.get("head_hash") != head:
        failures.append("index ledger checkpoint head_hash != ledger head "
                        "(ledger rewritten/forged or checkpoint stale)")

    seed_meta = index.get("seed") or {}
    # External anchor checkpoint (outside this repo/branch): the anchored
    # ledger prefix must still exist exactly. Coordinated rewrite of
    # ledger+index+seed inside the branch fails here.
    anchor_meta = index.get("anchor") or {}
    if anchor_meta:
        for f in ("repo", "path", "checkpoint_date", "ledger_entries", "ledger_head"):
            if f not in anchor_meta:
                failures.append(f"index anchor.{f} missing")
        if anchor_meta.get("repo") == home_repo:
            failures.append("index anchor.repo must be outside the mind repo")
    if anchor_file is not None:
        anchor = load_yaml_file(anchor_file, failures, "anchor checkpoint") or {}
        a_led = anchor.get("ledger") or {}
        a_entries, a_head = a_led.get("entries"), a_led.get("head_hash")
        if not isinstance(a_entries, int) or isinstance(a_entries, bool) or a_entries < 1:
            failures.append(f"anchor ledger.entries bad: {a_entries!r}")
        elif a_entries > len(ledger):
            failures.append(f"anchor checkpoint entries={a_entries} > live ledger "
                            f"{len(ledger)} (anchored history deleted/truncated)")
        elif not isinstance(a_head, str) or not SHA_RE.match(a_head):
            failures.append("anchor ledger.head_hash malformed")
        elif ledger[a_entries - 1]["entry_hash"] != a_head:
            failures.append("ANCHOR MISMATCH: anchored ledger prefix head "
                            f"{a_head[:12]} != live entry {a_entries} head "
                            f"{ledger[a_entries - 1]['entry_hash'][:12]} "
                            "(coordinated rewrite of anchored history?)")
        a_mind = anchor.get("mind") or {}
        if a_mind.get("repo") not in (None, home_repo):
            failures.append(f"anchor mind.repo {a_mind.get('repo')!r} != {home_repo!r}")
        a_seed = anchor.get("seed") or {}
        if a_entries == len(ledger) and a_seed.get("sha256") not in (None, seed_meta.get("sha256")):
            failures.append("ANCHOR MISMATCH: anchor seed sha256 != index seed sha256 "
                            "at same ledger length")
        if a_entries == len(ledger) and a_seed.get("regenerator_sha256") not in (None, seed_meta.get("regenerator_sha256")):
            failures.append("ANCHOR MISMATCH: anchor regenerator sha256 != index "
                            "regenerator sha256 at same ledger length")

    seed_path = os.path.join(mind, "seed", "seed.yaml")
    seed_py_path = os.path.join(mind, "seed", "seed.py")
    for label, path, key in (("seed.yaml", seed_path, "sha256"),
                             ("seed.py", seed_py_path, "regenerator_sha256")):
        recorded = seed_meta.get(key)
        if not isinstance(recorded, str) or not SHA_RE.match(recorded):
            failures.append(f"index seed.{key} missing/malformed")
        elif not os.path.isfile(path):
            failures.append(f"seed {label}: missing file")
        else:
            with open(path, "rb") as fh:
                digest = hashlib.sha256(fh.read()).hexdigest()
            if digest != recorded:
                failures.append(f"seed {label} hash drift: index={recorded[:12]} "
                                f"actual={digest[:12]}")
    seed = load_yaml_file(seed_path, failures, "seed/seed.yaml") if os.path.isfile(seed_path) else None
    if seed is not None:
        if seed.get("seed_version") != 2:
            failures.append(f"seed_version != 2: {seed.get('seed_version')!r}")
        seed_recs = seed.get("seed_records")
        if not isinstance(seed_recs, list):
            failures.append("seed seed_records must be a list of full records")
        else:
            by_id = {}
            for r in seed_recs:
                if isinstance(r, dict) and isinstance(r.get("id"), str):
                    by_id[r["id"]] = r
                else:
                    failures.append(f"seed record without id: {r!r}")
            if set(by_id) != set(recs):
                failures.append(f"seed records {sorted(by_id)} != live records "
                                f"{sorted(recs)} (seed stale; regrowth would lose records)")
            for rid in set(by_id) & set(recs):
                if by_id[rid] != recs[rid][1]:
                    failures.append(f"seed record {rid} differs from live record "
                                    "(seed stale; regrowth would lose provenance/history)")
        seed_ledger = seed.get("seed_ledger")
        if not isinstance(seed_ledger, list) or not seed_ledger:
            failures.append("seed seed_ledger must embed full ledger history")
        else:
            parsed = []
            for j, line in enumerate(seed_ledger, 1):
                try:
                    parsed.append(json.loads(line))
                except Exception:
                    failures.append(f"seed_ledger entry {j}: not valid JSON")
            if parsed != ledger[:len(parsed)]:
                failures.append("seed ledger is not an exact prefix of live ledger "
                                "(history lost/altered by regrowth)")
            seed_head = parsed[-1].get("entry_hash") if parsed else None
            if seed.get("ledger_head") != seed_head:
                failures.append("seed ledger_head != hash of last embedded ledger entry")
        snap = seed.get("index_snapshot") or {}
        live_sections = {s: (b or {}).get("records") for s, b in sections.items()}
        if (snap.get("sections") or {}) != live_sections:
            failures.append("seed index_snapshot sections != live index sections")
        for f in ("name", "schema_version", "created", "home_repo", "status"):
            if snap.get(f) != mind_meta.get(f):
                failures.append(f"seed index_snapshot.{f} != index mind.{f}")

    if os.path.isfile(seed_py_path):
        try:
            tree = ast.parse(open(seed_py_path, encoding="utf-8").read())
            templates = None
            for node in tree.body:
                if isinstance(node, ast.Assign) and any(
                        isinstance(t, ast.Name) and t.id == "TEMPLATES" for t in node.targets):
                    templates = ast.literal_eval(node.value)
            if not isinstance(templates, dict):
                failures.append("seed.py: TEMPLATES dict not found (regrowth incomplete)")
            else:
                if set(templates) != set(TEMPLATE_PATHS):
                    failures.append(f"seed.py templates {sorted(templates)} != "
                                    f"expected {sorted(TEMPLATE_PATHS)}")
                for rel, spec in templates.items():
                    try:
                        raw = zlib.decompress(base64.b85decode(spec["data_b85"]))
                    except Exception as e:
                        failures.append(f"seed.py template {rel}: undecodable: {e}")
                        continue
                    if hashlib.sha256(raw).hexdigest() != spec.get("sha256"):
                        failures.append(f"seed.py template {rel}: embedded hash mismatch")
                    live = os.path.join(mind, rel)
                    if not os.path.isfile(live):
                        failures.append(f"mind file {rel}: missing")
                    elif open(live, "rb").read() != raw:
                        failures.append(f"seed.py template {rel} differs from live file "
                                        "(regenerate seed templates; regrowth would "
                                        "restore a stale version)")
        except SyntaxError as e:
            failures.append(f"seed.py: syntax error {e}")

    # JSON twin must be fresh (regenerate with build_json_twin.py)
    twin_path = os.path.join(mind, "index.json")
    if not os.path.isfile(twin_path):
        failures.append("index.json twin missing")
    else:
        try:
            twin = json.load(open(twin_path, encoding="utf-8"))
            expect = {"generated_from": "mind/index.yaml", "index": index,
                      "records": {rid: rec for rid, (_n, rec) in sorted(recs.items())}}
            if twin != expect:
                failures.append("index.json twin is stale vs index.yaml+records "
                                "(run build_json_twin.py)")
        except json.JSONDecodeError as e:
            failures.append(f"index.json invalid JSON: {e}")

    ver_meta = index.get("verifiers") or {}
    ci_status = ver_meta.get("ci_status")
    workflow = os.path.join(root, ".github", "workflows", "mind-verify.yml")
    if ci_status == "installed":
        if not os.path.isfile(workflow):
            failures.append("index claims CI installed but "
                            ".github/workflows/mind-verify.yml does not exist")
    elif ci_status == "manual-template-not-installed":
        if os.path.isfile(workflow):
            failures.append("workflow file exists but index still claims manual "
                            "(update ci_status to installed, ledgered)")
        if not os.path.isfile(os.path.join(mind, "ci", "mind-verify.workflow.yml")):
            failures.append("CI template mind/ci/mind-verify.workflow.yml missing")
    else:
        failures.append("index verifiers.ci_status must state reality "
                        f"(installed | manual-template-not-installed), got {ci_status!r}")

    print(f"mind verify: {len(recs)} records, {len(indexed)} indexed, "
          f"{len(ledger)} ledger entries, {len(failures)} failures, "
          f"{len(warnings)} warnings")
    for f in failures:
        print("FAIL:", f)
    for w in warnings:
        print("WARN:", w)
    if not failures:
        print("PASS: mind is consistent with its official copies, ledger chain, "
              "index checkpoint and seed.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
