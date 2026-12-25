"""Federation advisor: one AI builds, a different AI reviews.

Roger Keyserling, 2026-12-06: "The builder should make suggestions. The
advisor should analyze those suggestions based on a slightly different
database and see if it's agreeable. Then the builder can initiate the
build after the reply. This should be set up automatically."

Usage (in GitHub Actions):
  python advisor.py --repo Keywebco/x --pr 12     review one PR
  python advisor.py --repo Keywebco/x --sweep     review every open PR not yet reviewed at its head
Env: GH_TOKEN (repo write); models come from optional GEMINI_API_KEY /
DEEPSEEK_API_KEY / MIMO_API_KEY secrets, else the live Federation Gatekeeper
(POST /ask with one pinned provider).
"""
import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agent-patterns"))
from anti_drift import with_guard  # noqa: E402
import gh  # noqa: E402
import llm  # noqa: E402
import rules  # noqa: E402
import canon_gate  # noqa: E402

MARK = "<!-- federation-advisor"
CFG = rules.CONFIG
DRY = os.getenv("ADVISOR_DRY_RUN") == "1"

SYSTEM = with_guard("""You are the ADVISOR in the Next-Xus HumanCodex Federation builder/advisor loop.
A different AI (the builder) proposed the pull request below. You did not write it.
Judge it from your own knowledge. Reply AGREE only if it is correct, safe, and fits the rules; otherwise CHANGES with concrete fixes.
Federation rules:
1. Public site links may only use next-xus.net, next-xus.org, next-xus.info or next-xus.biz (hyphenated). Never unhyphenated nextxus.* domains, next-xus.com, or Emergent hosts.
2. No secrets, keys or tokens in code or text.
3. Never delete or rewrite lesson, memory, ruling or sealed/immutable files (Echo 64: archive, never delete).
4. Free tools and free hosting only. Anything that costs money needs Roger's word.
5. Grok / xAI is never used inside Federation products: no Grok/xAI API calls, model names or keys in code or content. This is about what the code calls, NOT about who built the PR: the Chief of Staff and the Grok staff bots are Roger's appointed builders, and the builder's identity is never a reason for CHANGES.
6. Facts must be accurate and checkable; blog text should be plain, kind, and true. Write Next-Xus with the hyphen in new prose.
7. Old versions of rewritten published content must be archived, not deleted. Removing a scratch/test file, or undoing a change, is fine.
Judge only the diff in front of you. Do not ask for re-verification of the current date or of how this loop works; the date is given below.
Reply with ONLY a JSON object:
{"verdict":"AGREE" or "CHANGES","summary":"one or two plain sentences","reasons":["..."],"requested_changes":["..."],"costs_money":true/false,"factual_concerns":["..."]}""")


def builder_of(pr, commits):
    labels = [l["name"] for l in pr.get("labels", [])]
    for l in labels:
        if l.lower().startswith("builder:"):
            return l.split(":", 1)[1].strip()
    text = (pr.get("body") or "") + "\n" + "\n".join(c["commit"]["message"] for c in commits)
    m = re.search(r"(?im)^\s*Builder-Model:\s*([^\s]+)", text)
    if m:
        return m.group(1)
    m = re.search(r"(?im)Writer model:\s*`?([^`\s]+)", text)  # daily blog writer PRs
    if m:
        return m.group(1)
    m = re.search(r"<!-- autoblog: [^>]*writer=([^\s>]+)", text)
    if m:
        return m.group(1)
    return "unknown"


def prior_verdicts(repo, num):
    out = []
    for c in gh.paged(f"/repos/{repo}/issues/{num}/comments"):
        b = c.get("body") or ""
        m = re.search(r"<!-- federation-advisor sha=(\w+) verdict=(\w+)", b)
        if m:
            out.append({"sha": m.group(1), "verdict": m.group(2)})
    return out


def build_prompt(pr, files, builder, findings):
    parts = []
    budget = CFG["max_diff_chars"]
    for f in files:
        patch = f.get("patch") or "(no text diff shown)"
        chunk = f"### {f['filename']} ({f.get('status')}, +{f.get('additions')} -{f.get('deletions')})\n{patch}\n"
        if len(chunk) > budget:
            chunk = chunk[:max(budget, 0)] + "\n...(diff truncated)...\n"
        parts.append(chunk)
        budget -= len(chunk)
        if budget <= 0:
            parts.append("...(remaining files not shown)...")
            break
    rule_txt = "\n".join(f"- [{x['level']}] {x['msg']}" for x in findings) or "- none"
    today = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 6 * 3600))
    return (
        f"Today (America/Chicago): {today}\n"
        f"Repository: {pr['base']['repo']['full_name']}\nPR #{pr['number']}: {pr['title']}\n"
        f"Builder model: {builder}\n\nDescription:\n{(pr.get('body') or '(none)')[:3000]}\n\n"
        f"Automatic rule checks:\n{rule_txt}\n\nDiff:\n" + "\n".join(parts)
    )


def comment(repo, num, body):
    if DRY:
        print("DRY comment:\n" + body)
        return
    gh.post(f"/repos/{repo}/issues/{num}/comments", {"body": body})


def status(repo, sha, state, desc):
    if DRY:
        return
    try:
        gh.post(f"/repos/{repo}/statuses/{sha}", {"state": state, "context": "federation-advisor", "description": desc[:140]})
    except RuntimeError as e:
        print("status not set:", e)


def labels(repo, num, add=(), remove=()):
    if DRY:
        print("DRY labels +", add, "-", remove)
        return
    for r in remove:
        gh.remove_label(repo, num, r)
    if add:
        gh.add_labels(repo, num, list(add))


def merge(repo, pr):
    if DRY:
        print("DRY merge", pr["number"])
        return True, "dry run"
    for attempt in range(4):
        full = gh.get(f"/repos/{repo}/pulls/{pr['number']}")
        if full.get("mergeable") is None:
            time.sleep(5)
            continue
        if not full.get("mergeable"):
            return False, f"not mergeable ({full.get('mergeable_state')})"
        try:
            gh.put(f"/repos/{repo}/pulls/{pr['number']}/merge", {
                "merge_method": "squash",
                "sha": pr["head"]["sha"],
                "commit_title": f"{pr['title']} (#{pr['number']})",
                "commit_message": "Merged by the Federation advisor loop after an AGREE verdict.",
            })
            return True, "merged"
        except RuntimeError as e:
            return False, str(e)[:200]
    return False, "GitHub did not report mergeability"


def maybe_pages_build(repo):
    try:
        pages = gh.get(f"/repos/{repo}/pages")
        if pages.get("build_type") == "legacy":
            gh.post(f"/repos/{repo}/pages/builds", {})
    except RuntimeError as e:
        print("pages build request skipped:", str(e)[:120])


def review(repo, num):
    pr = gh.get(f"/repos/{repo}/pulls/{num}")
    sha = pr["head"]["sha"]
    if pr["state"] != "open" or pr.get("draft"):
        print(f"#{num}: skipped (closed or draft)")
        return
    if pr["head"]["repo"] is None or pr["head"]["repo"]["full_name"] != repo:
        print(f"#{num}: skipped (from a fork; never auto-merged)")
        return
    if pr["created_at"] < CFG["loop_start"]:
        print(f"#{num}: skipped (opened before the loop started; older PRs keep their old rules)")
        return
    if num in CFG["hold_prs"].get(repo.split("/")[-1], []):
        print(f"#{num}: skipped (on Roger's hold list)")
        return
    pr_labels = {l["name"] for l in pr.get("labels", [])}
    if pr_labels & {"needs-roger", "hold", "do-not-merge", "skip-advisor"}:
        print(f"#{num}: skipped (held: {sorted(pr_labels)})")
        return
    prior = prior_verdicts(repo, num)
    if any(p["sha"] == sha for p in prior):
        print(f"#{num}: already reviewed at {sha[:7]}")
        return

    files = gh.paged(f"/repos/{repo}/pulls/{num}/files")
    commits = gh.paged(f"/repos/{repo}/pulls/{num}/commits")
    builder = builder_of(pr, commits)
    bfam = llm.family_of(builder)
    findings = rules.check(repo, files, pr.get("body") or "")
    if (repo or "").split("/")[-1] == "nextxus-blog":
        def _file_at(r, path, ref):
            import base64
            import urllib.parse
            data = gh.get(f"/repos/{r}/contents/{urllib.parse.quote(path, safe='/')}?ref={ref}")
            if isinstance(data, dict) and data.get("encoding") == "base64":
                return base64.b64decode(data["content"]).decode("utf-8", "replace")
            return ""
        head_sha = (pr.get("head") or {}).get("sha") or sha
        findings.extend(canon_gate.check_pr(repo, files, head_sha, get_file=_file_at))
    advisors = llm.pick(exclude_families={bfam})

    verdict, data, used = None, None, None
    if advisors:
        try:
            used, text = llm.call_first(advisors, SYSTEM, build_prompt(pr, files, builder, findings), max_tokens=3000)
            data = llm.extract_json(text) or {"verdict": "CHANGES", "summary": "Advisor reply was not readable JSON.", "reasons": [text[:500]]}
            verdict = "AGREE" if str(data.get("verdict", "")).upper().startswith("AGREE") else "CHANGES"
        except Exception as e:
            print("advisor models failed:", e)
    if verdict is None:
        labels(repo, num, add=["advisor-unavailable"])
        status(repo, sha, "pending", "No advisor model answered; will retry")
        print(f"#{num}: no advisor available (builder family {bfam})")
        return
    labels(repo, num, remove=["advisor-unavailable"])

    levels = {f["level"] for f in findings}
    if "change" in levels and verdict == "AGREE":
        verdict = "CHANGES"
    if data.get("costs_money") is True:
        findings.append({"level": "block", "msg": "advisor judged this would cost money"})
        levels.add("block")

    round_no = 1 + sum(1 for p in prior if p["verdict"] == "CHANGES") if verdict == "CHANGES" else len(prior) + 1
    lines = [
        f"{MARK} sha={sha} verdict={verdict} model={used} builder={builder} round={round_no} -->",
        f"## Federation advisor: **{verdict}**",
        f"Builder: `{builder}` · Advisor: `{used}` ({llm.PROVIDERS[used]['model']}) · Head: `{sha[:7]}`",
        "",
        data.get("summary") or "",
    ]
    for title, key in (("Reasons", "reasons"), ("Requested changes", "requested_changes"), ("Fact concerns", "factual_concerns")):
        vals = [v for v in (data.get(key) or []) if str(v).strip()]
        if vals:
            lines += ["", f"**{title}**"] + [f"- {v}" for v in vals[:10]]
    if findings:
        lines += ["", "**Federation rule checks**"] + [f"- `{f['level']}` {f['msg']}" for f in findings]

    if "block" in levels:
        lines += ["", "Result: **held for Roger** (`needs-roger`). Nothing merges until Roger gives his word."]
        comment(repo, num, "\n".join(lines))
        labels(repo, num, add=["needs-roger"], remove=["advisor:agree", "advisor:changes"])
        status(repo, sha, "failure", "Held for Roger's word")
        return
    if verdict == "CHANGES":
        if round_no >= CFG["max_changes_rounds"]:
            lines += ["", f"Result: second disagreement, so this goes to Roger (`needs-roger`). The Chief of Staff relays it to the shared board."]
            comment(repo, num, "\n".join(lines))
            labels(repo, num, add=["needs-roger", "advisor:changes"], remove=["advisor:agree"])
        else:
            lines += ["", "Result: the builder gets one revision. Push a new commit to this branch and the advisor reviews it again."]
            comment(repo, num, "\n".join(lines))
            labels(repo, num, add=["advisor:changes"], remove=["advisor:agree"])
        status(repo, sha, "failure", f"Advisor asked for changes (round {round_no})")
        return

    # AGREE
    if "human" in levels:
        lines += ["", "Result: advisor agrees, but workflow files need a person to merge (`needs-human-merge`). The Chief of Staff can merge under Roger's standing merge rule."]
        comment(repo, num, "\n".join(lines))
        labels(repo, num, add=["advisor:agree", "needs-human-merge"], remove=["advisor:changes"])
        status(repo, sha, "success", "Advisor agrees; person merges")
        return
    status(repo, sha, "success", f"Advisor ({used}) agrees")
    ok, why = merge(repo, pr)
    lines += ["", "Result: **auto-merged** (squash) under the builder/advisor protocol Roger approved on 2026-12-06." if ok else f"Result: advisor agrees but merge failed: {why}"]
    comment(repo, num, "\n".join(lines))
    labels(repo, num, add=["advisor:agree"], remove=["advisor:changes"])
    if ok:
        maybe_pages_build(repo)
    print(f"#{num}: {verdict} by {used}; merge: {why}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--pr", type=int)
    ap.add_argument("--sweep", action="store_true")
    ap.add_argument("--min-age-min", type=int, default=0, help="sweep: skip PRs updated in the last N minutes")
    a = ap.parse_args()
    nums = [a.pr] if a.pr else []
    if a.sweep:
        cutoff = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 60 * a.min_age_min))
        nums = [p["number"] for p in gh.paged(f"/repos/{a.repo}/pulls?state=open") if p["updated_at"] <= cutoff]
    failures = 0
    for n in nums:
        try:
            review(a.repo, n)
        except Exception as e:
            failures += 1
            print(f"#{n}: error {str(e)[:300]}")
    sys.exit(1 if failures and not a.sweep else 0)


if __name__ == "__main__":
    main()
