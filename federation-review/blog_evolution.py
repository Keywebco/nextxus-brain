"""Weekly blog evolution: re-check an older post against fresh sources and
propose a rewrite as a PR. The PR goes through the Federation advisor loop
(a different model reviews it; AGREE auto-merges). Old versions are archived
in the blog repo, never deleted.

  python blog_evolution.py propose --blog-dir blog --repo Keywebco/nextxus-blog
  python blog_evolution.py revise  --blog-dir blog --repo Keywebco/nextxus-blog

Builder model: MiMo (MIMO_API_KEY). The advisor in nextxus-blog uses a
different family (Gemini/DeepSeek). Grok is never used. Research is free:
the pages the post itself cites, plus the Wikipedia API.
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agent-patterns"))
from anti_drift import with_guard  # noqa: E402
import gh  # noqa: E402
import llm  # noqa: E402
import rules  # noqa: E402
import canon_gate  # noqa: E402

BUILDER_ORDER = ["mimo"]  # builder family must differ from the blog advisor
MIN_AGE_DAYS = 7
EXCLUDE = re.compile(r"^prime-directives-")  # canon series: rewrites need Roger
UA = {"User-Agent": "NextXusFederationEvolution/1.0 (https://next-xus.net/nextxus-blog/)"}
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=-6))).date().isoformat()

WRITER_SYSTEM = with_guard("""You are the BUILDER in the Next-Xus Federation evolution loop. You revise an existing blog post so it stays true as knowledge grows.
Rules: keep Roger Keyserling's voice, title and structure; plain, warm, short sentences. Correct anything the sources show is wrong or outdated, sharpen vague claims, and add at most one short new paragraph if fresh sources add something useful. Do not invent facts, quotes or numbers; if a claim cannot be checked, soften it.
Links: keep existing links unless broken; new site links may only use next-xus.net, next-xus.org, next-xus.info or next-xus.biz; outside source links are fine. Never add scripts, iframes, trackers or forms. Write Next-Xus with the hyphen in new prose. Never mention Grok.
Return ONLY a JSON object: {"changed": true/false, "main_html": "<the full new inner HTML of the <main> element>", "change_notes": ["plain list of what changed and why, citing the source"], "sources_used": ["urls"]}""")


def run(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout


def fetch_text(url, limit=3500):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=20) as r:
            if "html" not in r.headers.get("Content-Type", "") and "text" not in r.headers.get("Content-Type", ""):
                return None
            raw = r.read(400000).decode("utf-8", "ignore")
    except Exception:
        return None
    raw = re.sub(r"(?is)<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", raw)
    txt = html.unescape(re.sub(r"(?s)<[^>]+>", " ", raw))
    return re.sub(r"\s+", " ", txt).strip()[:limit]


def wikipedia(query, n=2):
    out = []
    try:
        q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": n})
        with urllib.request.urlopen(urllib.request.Request("https://en.wikipedia.org/w/api.php?" + q, headers=UA), timeout=20) as r:
            hits = json.loads(r.read())["query"]["search"]
        for h in hits:
            q2 = urllib.parse.urlencode({"action": "query", "prop": "extracts", "explaintext": 1, "exintro": 1, "titles": h["title"], "format": "json"})
            with urllib.request.urlopen(urllib.request.Request("https://en.wikipedia.org/w/api.php?" + q2, headers=UA), timeout=20) as r:
                pages = json.loads(r.read())["query"]["pages"]
            for p in pages.values():
                url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(p["title"].replace(" ", "_"))
                out.append((url, (p.get("extract") or "")[:2500]))
    except Exception as e:
        print("wikipedia lookup failed:", type(e).__name__)
    return out


def split_main(doc):
    m = re.search(r'(?s)(<main id="main">)(.*?)(</main>)', doc)
    return (doc[:m.start(2)], m.group(2), doc[m.end(2):]) if m else None


def load_log(blog):
    p = os.path.join(blog, "evolution", "log.json")
    return json.load(open(p)) if os.path.exists(p) else {"posts": {}}


def pick_post(blog, log):
    cands = []
    for fn in sorted(os.listdir(os.path.join(blog, "posts"))):
        if not fn.endswith(".html") or EXCLUDE.search(fn):
            continue
        doc = open(os.path.join(blog, "posts", fn), encoding="utf-8").read()
        if re.search(r"(?i)>\s*DRAFT\b|class=\"[^\"]*draft", doc):
            continue
        m = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})', doc)
        published = m.group(1) if m else "2000-01-01"
        try:  # last time anyone changed the file (a fresh edit resets the clock)
            touched = run("git", "log", "-1", "--format=%cs", "--", f"posts/{fn}", cwd=blog).strip() or published
        except Exception:
            touched = published
        last = max(published, touched, log["posts"].get(fn, {}).get("last_evolved", "2000-01-01"))
        age = (dt.date.fromisoformat(TODAY) - dt.date.fromisoformat(last)).days
        if age >= MIN_AGE_DAYS:
            cands.append((last, fn))
    return sorted(cands)[0][1] if cands else None


def research(main_html):
    links = sorted(set(re.findall(r'href="(https?://[^"]+)"', main_html)))
    links = [l for l in links if "next-xus." not in l and "github.com/Keywebco" not in l][:6]
    notes = []
    for l in links:
        t = fetch_text(l)
        notes.append((l, t if t else "(could not load this source; treat its claims as unverified)"))
    return notes


def ask_builder(user):
    names = llm.pick(order=BUILDER_ORDER)
    if not names:
        raise SystemExit("No builder model configured (needs MIMO_API_KEY in nextxus-brain).")
    used, text = llm.call_first(names, WRITER_SYSTEM, user, max_tokens=6000, temperature=0.4)
    data = llm.extract_json(text)
    if not data:
        raise SystemExit("Builder reply was not JSON; nothing proposed.")
    return used, data


def validate(old_main, new_main, filename="post.html", full_html=None):
    if not new_main or len(new_main) < 0.6 * len(old_main) or len(new_main) > 1.7 * len(old_main):
        return "new text length is out of range"
    if re.search(r"(?i)<(script|iframe|form|object|embed)\b", new_main):
        return "new text adds a script, iframe or form"
    if rules.BAD_DOMAIN.search(new_main):
        return "new text has a non-Federation site link"
    if re.search(r"(?i)grok|x\.ai", new_main) and not re.search(r"(?i)grok|x\.ai", old_main):
        return "new text mentions Grok"
    hits = canon_gate.check_text(full_html or new_main, filename)
    if hits:
        return "canon gate: " + hits[0]["msg"]
    return None


def propose(blog, repo):
    log = load_log(blog)
    fn = pick_post(blog, log)
    if not fn:
        print(f"No post is {MIN_AGE_DAYS}+ days past its last check. Nothing to evolve this week.")
        return
    path = os.path.join(blog, "posts", fn)
    doc = open(path, encoding="utf-8").read()
    head, main, tail = split_main(doc)
    title = re.sub(r"<[^>]+>", "", (re.search(r"(?s)<h1>(.*?)</h1>", main) or [None, fn])[1])
    srcs = research(main)
    qtxt = llm.call_first(llm.pick(order=BUILDER_ORDER), "List 3 short Wikipedia search queries that would check the main factual claims of this post. One per line, no numbering.", re.sub(r"<[^>]+>", " ", main)[:6000], max_tokens=200)[1]
    for q in [q.strip("-* ").strip() for q in qtxt.splitlines() if q.strip()][:3]:
        srcs += wikipedia(q)
    src_txt = "\n\n".join(f"SOURCE {u}\n{t}" for u, t in srcs)
    used, data = ask_builder(f"Today is {TODAY}. Post file: posts/{fn}\nTitle: {title}\n\nCURRENT <main> HTML:\n{main}\n\nFRESH SOURCES:\n{src_txt[:20000]}")
    entry = log["posts"].setdefault(fn, {})
    if not data.get("changed") or data.get("main_html", "").strip() == main.strip():
        print(f"{fn}: builder found nothing to change; logging the check.")
        entry["last_evolved"] = TODAY
        entry.setdefault("checks", []).append({"date": TODAY, "result": "no change", "model": used})
        return commit_log_only(blog, repo, log, fn)
    new_main = data["main_html"]
    bad = validate(main, new_main, fn, head + new_main + tail)
    if bad:
        print(f"{fn}: rewrite rejected before PR ({bad}).")
        return
    slug = fn[:-5]
    arch_rel = f"archive/evolution/{slug}/{TODAY}.html"
    os.makedirs(os.path.join(blog, os.path.dirname(arch_rel)), exist_ok=True)
    open(os.path.join(blog, arch_rel), "w", encoding="utf-8").write(doc)
    note = (f'\n<p class="evolution-note"><em>Revised {TODAY} after a fresh source check by the Federation evolution loop. '
            f'<a href="https://next-xus.net/nextxus-blog/{arch_rel}">Earlier version</a>.</em></p>\n')
    new_main = re.sub(r'(?s)\n?<p class="evolution-note">.*?</p>\n?', "\n", new_main).rstrip() + note
    open(path, "w", encoding="utf-8").write(head + new_main + tail)
    entry["last_evolved"] = TODAY
    entry.setdefault("checks", []).append({"date": TODAY, "result": "rewrite proposed", "model": used, "archive": arch_rel})
    os.makedirs(os.path.join(blog, "evolution"), exist_ok=True)
    json.dump(log, open(os.path.join(blog, "evolution", "log.json"), "w"), indent=2)
    branch = f"evolution/{slug}-{TODAY}"
    notes = "\n".join(f"- {n}" for n in data.get("change_notes", [])[:12]) or "- (none given)"
    used_src = "\n".join(f"- {u}" for u in data.get("sources_used", [])[:12]) or "\n".join(f"- {u}" for u, _ in srcs[:12])
    body = (f"Weekly evolution rewrite of `posts/{fn}`, proposed by the builder (`{used}`).\n\n"
            f"What changed:\n{notes}\n\nSources checked:\n{used_src}\n\n"
            f"The earlier version is archived at `{arch_rel}` (never deleted).\n"
            f"A different AI (the Federation advisor) reviews this PR. AGREE merges it; CHANGES gets one revision.\n\n"
            f"Builder-Model: {used}")
    run("git", "checkout", "-b", branch, cwd=blog)
    run("git", "add", "-A", cwd=blog)
    run("git", "commit", "-m", f"Evolution: {title}\n\n{body}", cwd=blog)
    run("git", "push", "origin", branch, cwd=blog)
    print(f"Pushed {branch}; nextxus-blog's evolution-pr workflow opens the PR and calls the advisor.")


def commit_log_only(blog, repo, log, fn):
    os.makedirs(os.path.join(blog, "evolution"), exist_ok=True)
    json.dump(log, open(os.path.join(blog, "evolution", "log.json"), "w"), indent=2)
    branch = f"evolution/check-{fn[:-5]}-{TODAY}"
    run("git", "checkout", "-b", branch, cwd=blog)
    run("git", "add", "evolution/log.json", cwd=blog)
    run("git", "commit", "-m", f"Evolution check log: {fn} (no change)\n\nThe builder re-checked this post against fresh sources and found nothing to change. This PR only records the check.\n\nBuilder-Model: mimo", cwd=blog)
    run("git", "push", "origin", branch, cwd=blog)
    print(f"Pushed {branch}; nextxus-blog opens the PR.")


def revise(blog, repo):
    """One revision cycle for evolution PRs the advisor sent back."""
    for pr in gh.paged(f"/repos/{repo}/pulls?state=open"):
        names = {l["name"] for l in pr["labels"]}
        if not {"evolution", "advisor:changes"} <= names or "needs-roger" in names:
            continue
        comments = gh.paged(f"/repos/{repo}/issues/{pr['number']}/comments")
        verdicts = [c for c in comments if "<!-- federation-advisor sha=" in (c.get("body") or "")]
        if not verdicts or f"sha={pr['head']['sha']} verdict=CHANGES" not in verdicts[-1]["body"]:
            continue
        if sum("verdict=CHANGES" in c["body"] for c in verdicts) != 1:
            continue
        files = [f["filename"] for f in gh.paged(f"/repos/{repo}/pulls/{pr['number']}/files") if f["filename"].startswith("posts/")]
        if not files:
            continue
        run("git", "fetch", "origin", pr["head"]["ref"], cwd=blog)
        run("git", "checkout", "-B", pr["head"]["ref"], f"origin/{pr['head']['ref']}", cwd=blog)
        path = os.path.join(blog, files[0])
        doc = open(path, encoding="utf-8").read()
        head, main, tail = split_main(doc)
        used, data = ask_builder(f"Today is {TODAY}. The advisor (a different AI) asked for changes to your rewrite. Apply them faithfully.\n\nADVISOR COMMENT:\n{verdicts[-1]['body'][:6000]}\n\nCURRENT <main> HTML:\n{main}")
        new_main = data.get("main_html") or ""
        if validate(main, new_main):
            print(f"#{pr['number']}: revision rejected ({validate(main, new_main)}); leaving for the advisor's second look")
            continue
        open(path, "w", encoding="utf-8").write(head + new_main + tail)
        run("git", "commit", "-am", f"Evolution: revise after advisor review\n\nBuilder-Model: {used}", cwd=blog)
        run("git", "push", "origin", pr["head"]["ref"], cwd=blog)
        print(f"#{pr['number']}: revision pushed")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["propose", "revise"])
    ap.add_argument("--blog-dir", required=True)
    ap.add_argument("--repo", required=True)
    a = ap.parse_args()
    (propose if a.mode == "propose" else revise)(a.blog_dir, a.repo)
