#!/usr/bin/env python3
"""M1 acceptance tests for the clean mind. Stdlib only.

Mutation tests: each deliberately breaks one class (schema, provenance,
pinned commit, ledger history, index, seed, CI claim, hash drift) in a
sandbox copy and requires verify.py to FAIL with a specific diagnosis.
Regrow test: delete-and-regrow into a fresh directory from the seed
alone, then the regrown mind must verify PASS with records
byte-identical and ledger history preserved (+1 regrow entry).

Run: python3 -m unittest discover -s mind/tests -v
     python3 mind/tests/test_mind.py
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, unittest

MIND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_COMMIT = "5281c7cb86f6ae825098aac3f39aea6e52a52d07"
sys.path.insert(0, MIND)
import verify as V


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def regrow_date(repo):
    """Regrow entry date must not go backwards vs the last ledger entry."""
    with open(os.path.join(repo, "mind/ledger/ledger.jsonl")) as f:
        return max(["2026-12-16"] + [json.loads(l)["date"] for l in f if l.strip()])


def build_fixture(base):
    """Sandbox git repo: official-copy stubs + mind pinned to them."""
    repo = os.path.join(base, "repo")
    shutil.copytree(MIND, os.path.join(repo, "mind"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    failures = []
    recs = V.load_records(os.path.join(repo, "mind"), failures)
    assert not failures, failures
    new_sha = {}
    for rid, (_n, rec) in recs.items():
        path = os.path.join(repo, rec["source"]["path"])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        content = f"official copy stub for {rid}\n".encode()
        with open(path, "wb") as f:
            f.write(content)
        new_sha[rec["source"]["sha256"]] = hashlib.sha256(content).hexdigest()
    run(["git", "init", "-q", repo])
    run(["git", "-C", repo, "config", "user.email", "test@example.invalid"])
    run(["git", "-C", repo, "config", "user.name", "Mind Test"])
    run(["git", "-C", repo, "add", "-A", "--", "00-immutable", "04-builds", "framework"])
    # repo-level CI workflow lives outside mind/; copy it so the fixture
    # reflects reality (index ci_status must match workflow presence)
    wf = os.path.join(os.path.dirname(MIND), ".github", "workflows", "mind-verify.yml")
    if os.path.isfile(wf):
        os.makedirs(os.path.join(repo, ".github", "workflows"), exist_ok=True)
        shutil.copy2(wf, os.path.join(repo, ".github", "workflows", "mind-verify.yml"))
    rc, out = run(["git", "-C", repo, "commit", "-qm", "official copies"])
    assert rc == 0, out
    rc, pinned = run(["git", "-C", repo, "rev-parse", "HEAD"])
    pinned = pinned.strip()
    # re-pin records + seed records to sandbox commit/hashes
    for rid, (name, _rec) in recs.items():
        p = os.path.join(repo, "mind", "records", name)
        text = open(p).read().replace(OLD_COMMIT, pinned)
        for old, new in new_sha.items():
            text = text.replace(old, new)
        open(p, "w").write(text)
    seed_path = os.path.join(repo, "mind", "seed", "seed.yaml")
    out_lines = []
    for line in open(seed_path).read().splitlines():
        if line.startswith('  - "{'):  # embedded ledger history: untouched
            out_lines.append(line)
            continue
        line = line.replace(OLD_COMMIT, pinned)
        for old, new in new_sha.items():
            line = line.replace(old, new)
        out_lines.append(line)
    seed_text = "\n".join(out_lines) + "\n"
    open(seed_path, "w").write(seed_text)
    index_path = os.path.join(repo, "mind", "index.yaml")
    index = V.parse_simple_yaml(open(index_path).read())
    text = open(index_path).read().replace(
        index["seed"]["sha256"], hashlib.sha256(seed_text.encode()).hexdigest())
    open(index_path, "w").write(text)
    rc, out = run([sys.executable, os.path.join(repo, "mind", "build_json_twin.py")])
    assert rc == 0, out
    return repo


def verify(repo, mind=None):
    return run([sys.executable, os.path.join(mind or os.path.join(repo, "mind"),
                                             "verify.py"),
                "--report", "--root", repo, "--mind",
                mind or os.path.join(repo, "mind"), "--require-git"])


class MindAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="mind-fixture-")
        cls.fixture = build_fixture(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def copy(self):
        base = tempfile.mkdtemp(prefix="mind-mutation-")
        self.addCleanup(shutil.rmtree, base, True)
        repo = os.path.join(base, "repo")
        shutil.copytree(self.fixture, repo)
        return repo

    def mutate_file(self, repo, rel, old, new, count=1):
        p = os.path.join(repo, rel)
        text = open(p).read()
        self.assertIn(old, text, f"{old!r} not in {rel}")
        open(p, "w").write(text.replace(old, new, count))

    def assert_fails(self, repo, needle):
        rc, out = verify(repo)
        self.assertEqual(rc, 1, out)
        self.assertIn(needle, out)

    def test_baseline_passes(self):
        rc, out = verify(self.copy())
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS", out)

    def test_bogus_verifier_result_fails(self):
        repo = self.copy()
        self.mutate_file(repo, "mind/records/NX-CANON-directives-seal.yaml",
                         "result: pass", "result: bogus")
        self.assert_fails(repo, "verifier.result bad enum 'bogus'")

    def test_nonexistent_ledger_ref_fails(self):
        repo = self.copy()
        self.mutate_file(repo, "mind/records/NX-CANON-directives-seal.yaml",
                         'ledger_ref: "LEDGER-0001"',
                         'ledger_ref: "LEDGER-NONEXISTENT"')
        self.assert_fails(repo, "does not exist in ledger")

    def test_placeholder_commit_fails(self):
        repo = self.copy()
        rec = open(os.path.join(
            repo, "mind/records/NX-CANON-directives-seal.yaml")).read()
        pinned = [l for l in rec.splitlines() if "commit:" in l][0].split('"')[1]
        self.mutate_file(repo, "mind/records/NX-CANON-directives-seal.yaml",
                         pinned, "f" * 40)
        self.assert_fails(repo, "obvious placeholder")

    def test_nonexistent_commit_fails(self):
        repo = self.copy()
        rec = open(os.path.join(
            repo, "mind/records/NX-CANON-directives-seal.yaml")).read()
        pinned = [l for l in rec.splitlines() if "commit:" in l][0].split('"')[1]
        self.mutate_file(repo, "mind/records/NX-CANON-directives-seal.yaml",
                         pinned, "1234567890abcdef1234567890abcdef12345678")
        self.assert_fails(repo, "does not exist in this repo")

    def _ledger_lines(self, repo):
        p = os.path.join(repo, "mind/ledger/ledger.jsonl")
        return p, [l for l in open(p).read().splitlines() if l.strip()]

    def test_ledger_delete_fails(self):
        repo = self.copy()
        p, lines = self._ledger_lines(repo)
        open(p, "w").write(lines[1] + "\n")  # delete creation entry
        self.assert_fails(repo, "seq")

    def test_ledger_truncate_fails(self):
        repo = self.copy()
        p, lines = self._ledger_lines(repo)
        open(p, "w").write(lines[0] + "\n")  # delete last entry
        self.assert_fails(repo, "checkpoint")

    def test_ledger_rewrite_fails(self):
        repo = self.copy()
        p, lines = self._ledger_lines(repo)
        e = json.loads(lines[0]); e["reason"] = "rewritten history"
        lines[0] = json.dumps(e)
        open(p, "w").write("\n".join(lines) + "\n")
        self.assert_fails(repo, "entry_hash mismatch")

    def test_ledger_reorder_fails(self):
        repo = self.copy()
        p, lines = self._ledger_lines(repo)
        open(p, "w").write("\n".join(reversed(lines)) + "\n")
        self.assert_fails(repo, "seq")

    def test_ledger_forge_append_fails(self):
        repo = self.copy()
        p, lines = self._ledger_lines(repo)
        head = json.loads(lines[-1])["entry_hash"]
        forged = {"seq": 3, "id": "LEDGER-0003", "date": "2026-12-16",
                  "change": "amend", "reason": "forged", "actor": "attacker",
                  "records": ["NX-CANON-directives-seal"], "prev_hash": head}
        forged["entry_hash"] = V.ledger_entry_hash(forged)
        open(p, "w").write("\n".join(lines + [json.dumps(forged)]) + "\n")
        self.assert_fails(repo, "checkpoint")

    def test_hash_drift_fails(self):
        repo = self.copy()
        with open(os.path.join(repo, "00-immutable/SEAL.yaml"), "a") as f:
            f.write("tampered\n")
        self.assert_fails(repo, "HASH DRIFT")

    def test_index_membership_removal_fails(self):
        repo = self.copy()
        self.mutate_file(repo, "mind/index.yaml",
                         "records: [NX-PRODUCTS-catalog]", "records: []")
        self.assert_fails(repo, "record not in index")

    def test_seed_tamper_fails(self):
        repo = self.copy()
        self.mutate_file(repo, "mind/seed/seed.yaml",
                         "Sealed fingerprints", "Tampered fingerprints")
        self.assert_fails(repo, "seed")

    def test_bad_status_enum_fails(self):
        repo = self.copy()
        self.mutate_file(repo, "mind/records/NX-PRODUCTS-catalog.yaml",
                         "status: official", "status: supreme")
        self.assert_fails(repo, "bad status 'supreme'")

    def test_unknown_key_fails(self):
        repo = self.copy()
        p = os.path.join(repo, "mind/records/NX-PRODUCTS-catalog.yaml")
        open(p, "a").write("secret_note: hello\n")
        self.assert_fails(repo, "unknown keys")

    def test_yaml_anchor_rejected(self):
        repo = self.copy()
        self.mutate_file(repo, "mind/records/NX-PRODUCTS-catalog.yaml",
                         "status: official", "status: &a official")
        self.assert_fails(repo, "YAML rejected")

    def test_ci_installed_lie_fails(self):
        repo = self.copy()
        # a CI claim that contradicts reality must fail, in either direction
        idx = open(os.path.join(repo, "mind/index.yaml")).read()
        if "ci_status: installed" in idx:
            self.mutate_file(repo, "mind/index.yaml",
                             "ci_status: installed",
                             "ci_status: manual-template-not-installed")
            self.assert_fails(repo, "still claims manual")
        else:
            self.mutate_file(repo, "mind/index.yaml",
                             "ci_status: manual-template-not-installed",
                             "ci_status: installed")
            self.assert_fails(repo, "claims CI installed")

    def test_external_anchor_prefix_and_tamper(self):
        repo = self.copy()
        anchor = os.path.join(os.path.dirname(repo), "anchor.yaml")
        head = json.loads(open(os.path.join(
            repo, "mind/ledger/ledger.jsonl")).readlines()[-1])["entry_hash"]
        entries = len([l for l in open(os.path.join(
            repo, "mind/ledger/ledger.jsonl")) if l.strip()])
        def write_anchor(h):
            open(anchor, "w").write(
                "anchor_version: 1\n"
                'checkpoint_date: "2026-12-16"\n'
                "mind:\n"
                '  repo: "Keywebco/nextxus-brain"\n'
                "ledger:\n"
                f"  entries: {entries}\n"
                f'  head_hash: "{h}"\n')
        def verify_anchor():
            return run([sys.executable, os.path.join(repo, "mind/verify.py"),
                        "--report", "--root", repo, "--mind",
                        os.path.join(repo, "mind"), "--require-git",
                        "--anchor-file", anchor])
        write_anchor(head)
        rc, out = verify_anchor()
        self.assertEqual(rc, 0, out)
        write_anchor("0" * 64)
        rc, out = verify_anchor()
        self.assertEqual(rc, 1, out)
        self.assertIn("ANCHOR MISMATCH", out)


    def test_regrow_fresh_dir_passes_and_preserves(self):
        repo = self.copy()
        dest = os.path.join(os.path.dirname(repo), "regrown-mind")
        rc, out = run([sys.executable,
                       os.path.join(repo, "mind/seed/seed.py"),
                       "--regrow", dest, "--source-root", repo,
                       "--date", regrow_date(repo)])
        self.assertEqual(rc, 0, out)
        for rel in ("index.yaml", "index.json", "README.md", "verify.py",
                    "build_json_twin.py", "schema/record.schema.yaml",
                    "ci/mind-verify.workflow.yml", "seed/seed.yaml",
                    "seed/seed.py", "ledger/ledger.jsonl"):
            self.assertTrue(os.path.isfile(os.path.join(dest, rel)), rel)
        # records byte-identical
        for name in os.listdir(os.path.join(repo, "mind/records")):
            self.assertEqual(
                open(os.path.join(repo, "mind/records", name), "rb").read(),
                open(os.path.join(dest, "records", name), "rb").read(), name)
        # ledger history preserved + regrow entry, chain valid
        orig = [json.loads(l) for l in
                open(os.path.join(repo, "mind/ledger/ledger.jsonl"))]
        regrown = [json.loads(l) for l in
                   open(os.path.join(dest, "ledger/ledger.jsonl"))]
        self.assertEqual(regrown[:len(orig)], orig)
        self.assertEqual(len(regrown), len(orig) + 1)
        self.assertEqual(regrown[-1]["change"], "regrow")
        self.assertEqual(regrown[-1]["prev_hash"], orig[-1]["entry_hash"])
        rc, out = verify(repo, mind=dest)
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS", out)

    def test_regrow_refuses_nonempty_and_live(self):
        repo = self.copy()
        nonempty = os.path.join(os.path.dirname(repo), "nonempty")
        os.makedirs(nonempty)
        open(os.path.join(nonempty, "keep.txt"), "w").write("keep")
        rc, out = run([sys.executable, os.path.join(repo, "mind/seed/seed.py"),
                       "--regrow", nonempty, "--source-root", repo])
        self.assertNotEqual(rc, 0, out)
        self.assertIn("REFUSED", out)
        self.assertEqual(open(os.path.join(nonempty, "keep.txt")).read(), "keep")
        rc, out = run([sys.executable, os.path.join(repo, "mind/seed/seed.py"),
                       "--regrow", os.path.join(repo, "mind"),
                       "--source-root", repo, "--force-overwrite"])
        self.assertNotEqual(rc, 0, out)
        self.assertIn("live mind", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
