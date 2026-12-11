"""Hard Federation rules checked on every PR before any model is asked.

Results:
  block  -> never auto-merge; label needs-roger (secrets, sealed files,
            deleted lessons, money, paid deploys)
  change -> the advisor verdict becomes CHANGES (fixable by the builder)
  human  -> advisor may agree, but a person must merge (workflow files)
  note   -> informational only
"""
import json
import os
import re

HERE = os.path.dirname(__file__)
CONFIG = json.load(open(os.path.join(HERE, "config.json")))

SECRET_PATTERNS = [
    (r"sk-[A-Za-z0-9_\-]{20,}", "OpenAI/DeepSeek-style secret key"),
    (r"sk-ant-[A-Za-z0-9_\-]{20,}", "Anthropic key"),
    (r"gh[pousr]_[A-Za-z0-9]{30,}", "GitHub token"),
    (r"github_pat_[A-Za-z0-9_]{30,}", "GitHub fine-grained token"),
    (r"AIza[0-9A-Za-z_\-]{30,}", "Google API key"),
    (r"xai-[A-Za-z0-9]{20,}", "xAI key"),
    (r"AKIA[0-9A-Z]{16}", "AWS access key"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key"),
    (r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"][A-Za-z0-9_\-]{24,}['\"]", "hard-coded credential"),
]
GROK_PATTERNS = [r"api\.x\.ai", r"XAI_API_KEY", r"['\"]grok-[0-9a-z\-]+['\"]", r"xai/grok"]
BAD_DOMAIN = re.compile(
    r"https?://(?:www\.)?(nextxus\.(?:online|studio|tech|org|help|space|net|info|com|biz)"
    r"|next-xus\.com|[a-z0-9\-]+\.preview\.emergentagent\.com|[a-z0-9\-]+\.emergent\.(?:host|sh)|[a-z0-9\-]+\.emergentagent\.com)",
    re.I,
)
ONRENDER = re.compile(r"https?://[a-z0-9\-]+\.onrender\.com", re.I)
# Plain-text mentions (no https://) of legacy addresses, e.g. a footer label "nextxus.studio".
# Same pattern as legacy_guard.py, which also runs as a CI check (legacy-link-guard.yml).
import legacy_guard  # noqa: E402


def _added_lines(patch):
    return [l[1:] for l in (patch or "").splitlines() if l.startswith("+") and not l.startswith("+++")]


def check(repo, files, body=""):
    """files: list of GitHub PR file dicts (filename, status, patch)."""
    findings = []
    name = repo.split("/")[-1]

    def add(level, msg):
        findings.append({"level": level, "msg": msg})

    if name in CONFIG["paid_deploy_repos"]:
        add("block", f"{name} auto-deploys a paid Render service; Roger's word is needed before merge")

    for f in files:
        fn = f["filename"]
        st = f.get("status")
        low = fn.lower()
        if any(re.search(p, fn) for p in CONFIG["sealed_paths"]):
            add("block", f"touches a sealed/immutable file: {fn}")
        if st == "removed" and any(re.search(p, low) for p in CONFIG["protected_delete_paths"]):
            add("block", f"deletes a protected lesson/memory file: {fn}")
        if low.startswith(".github/workflows/"):
            add("human", f"changes a workflow file: {fn}")
        if any(re.search(p, low) for p in CONFIG["money_paths"]):
            add("block", f"touches a file that can change paid plans or billing: {fn}")
        added = _added_lines(f.get("patch"))
        text = "\n".join(added)
        for pat, label in SECRET_PATTERNS:
            if re.search(pat, text):
                add("block", f"possible secret ({label}) added in {fn}")
        for pat in GROK_PATTERNS:
            if re.search(pat, text):
                add("change", f"Grok/xAI use added in {fn}; Federation never uses Grok")
                break
        for m in sorted(set(x.group(0) for x in BAD_DOMAIN.finditer(text))):
            add("change", f"non-Federation site URL {m} in {fn}; use next-xus.net/.org/.info/.biz")
        if not low.endswith(legacy_guard.BINARY_EXT) and not legacy_guard.exempt(fn):
            seen = set(x.group(0).lower() for x in BAD_DOMAIN.finditer(text))
            for line in added:
                for h in legacy_guard.scan_line(line):
                    if "onrender.com" not in h.lower() and not any(h.lower() in s_ for s_ in seen):
                        seen.add(h.lower())
                        add("change", f"legacy address '{h}' in {fn}; use the matching page on next-xus.net/.org/.info/.biz")
        for m in sorted(set(x.group(0) for x in ONRENDER.finditer(text))):
            if not any(ok in m for ok in CONFIG["allowed_onrender_apis"]):
                add("note", f"onrender.com URL {m} in {fn}; fine for an API, not for a public site link")
        if f.get("patch") is None and st != "removed" and not fn.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp3", ".mp4", ".pdf")):
            add("note", f"{fn} diff too large to show; advisor saw only part of it")
    for kw in CONFIG["money_words"]:
        if re.search(kw, body or "", re.I):
            add("block", f"description mentions spending ('{kw}'); Roger's word is needed")
            break
    return findings
