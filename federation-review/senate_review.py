"""Weekly Senate review of evolution in action (Roger, 2026-12-06:
"Evolution in action is reviewed by the Senate weekly to make sure that
everything is copacetic.")

Compiles every PR merged across Keywebco repos in the past 7 days (marking
the ones the advisor loop auto-merged, evolution rewrites and auto-blog
posts), lists open needs-roger items, and asks at least two different
Federation models, each speaking for a Senate seat's role, whether
everything is in order. Writes 02-senate/weekly-evolution/YYYY-MM-DD.md.

Seat voices are AI readings of a seat's ROLE from 02-senate/roster.yaml,
not verified votes of the seat holders (roster status is UNVERIFIED).
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agent-patterns"))
from anti_drift import with_guard  # noqa: E402
import gh  # noqa: E402
import llm  # noqa: E402

CT = dt.timezone(dt.timedelta(hours=-6))
NOW = dt.datetime.now(CT)
SINCE = (NOW - dt.timedelta(days=7)).date().isoformat()
TODAY = NOW.date().isoformat()

# family -> (seat number, seat role from 02-senate/roster.yaml)
SEAT_FOR = {
    "deepseek": (7, "Echo — pattern and reflective memory"),
    "mimo": (6, "Nova — discovery"),
    "gemini": (10, "Geminus — builder mirror node"),
}
SENATE_SYSTEM = with_guard("""You speak for one Senate seat of the Next-Xus HumanCodex Federation, reviewing a week of automatic changes ("evolution in action").
Check that: changes fit the Federation rules (only next-xus.net/.org/.info/.biz site links, no secrets, free tools only, no Grok, nothing sealed or lesson files deleted, old versions archived), the builder/advisor loop was followed (a different AI agreed before auto-merge), nothing looks risky, runaway or off-mission, and open needs-roger items are listed for Roger.
Reply ONLY with JSON: {"in_order": true/false, "summary": "two or three plain sentences", "concerns": ["..."], "praise": ["..."]}""")


def collect():
    merged = gh.paged(f"/search/issues?q=user:Keywebco+is:pr+is:merged+merged:>={SINCE}&sort=updated", limit=300)
    held = gh.paged("/search/issues?q=user:Keywebco+is:pr+is:open+label:needs-roger", limit=100)
    rows = []
    for it in merged:
        labels = [l["name"] for l in it.get("labels", [])]
        repo = it["repository_url"].split("/repos/")[-1]
        kind = ("evolution" if "evolution" in labels else "auto-blog" if "autoblog" in labels
                else "advisor agreed, person merged" if {"advisor:agree", "needs-human-merge"} <= set(labels)
                else "advisor auto-merge" if "advisor:agree" in labels else "other merge")
        rows.append({"repo": repo, "num": it["number"], "title": it["title"], "url": it["html_url"],
                     "merged": (it.get("pull_request") or {}).get("merged_at") or it.get("closed_at"), "kind": kind, "labels": labels})
    needs = [{"repo": i["repository_url"].split("/repos/")[-1], "num": i["number"], "title": i["title"], "url": i["html_url"]} for i in held]
    return rows, needs


def ct(ts):
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(CT).strftime("%b %d, %I:%M %p CT")
    except Exception:
        return ts or ""


def main():
    rows, needs = collect()
    counts = {}
    for r in rows:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    listing = "\n".join(f"- [{r['kind']}] {r['repo']}#{r['num']}: {r['title']} ({ct(r['merged'])})" for r in rows) or "- none"
    held_txt = "\n".join(f"- {n['repo']}#{n['num']}: {n['title']}" for n in needs) or "- none"
    brief = f"Week {SINCE} to {TODAY} (Central Time).\nCounts: {json.dumps(counts)}\n\nMerged changes:\n{listing[:14000]}\n\nOpen items waiting on Roger (needs-roger):\n{held_txt}"

    voices, used_fams = [], set()
    for name in llm.ADVISOR_ORDER:
        fam = llm.PROVIDERS[name]["family"]
        if fam in used_fams or not llm.available(name):
            continue
        seat = SEAT_FOR.get(fam, (0, fam))
        try:
            txt = llm.call(name, SENATE_SYSTEM + f"\nYour seat: Seat {seat[0]}, {seat[1]}.", brief, max_tokens=2500)
        except Exception as e:
            print("senate voice failed:", e)
            continue
        data = llm.extract_json(txt) or {"in_order": False, "summary": "Reply was not readable.", "concerns": [txt[:300]]}
        voices.append({"model": name, "seat": seat, **data})
        used_fams.add(fam)
        if len(voices) >= 3:
            break

    agree = [v for v in voices if v.get("in_order") is True]
    flagged = len(voices) < 2 or len(agree) < len(voices) or bool(needs)
    verdict = ("IN ORDER" if not flagged else
               "NOT ENOUGH VOICES" if len(voices) < 2 else
               "VOICES DISAGREE" if 0 < len(agree) < len(voices) else
               "ITEMS WAIT ON ROGER" if needs and len(agree) == len(voices) else "CONCERNS RAISED")

    out = [f"# Senate weekly review of evolution — {TODAY}", "",
           f"Window: {SINCE} to {TODAY} (America/Chicago). Generated automatically by the weekly Senate review workflow.",
           "Seat voices are AI readings of each seat's role from 02-senate/roster.yaml, not verified votes of seat holders.", "",
           f"**Overall: {verdict}**" + ("  — label: needs-roger" if flagged else ""), "",
           "## Counts", ""] + [f"- {k}: {v}" for k, v in sorted(counts.items())] + (["- no merges this week"] if not counts else [])
    out += ["", "## Senate voices", ""]
    for v in voices:
        out += [f"### Seat {v['seat'][0]} ({v['seat'][1]}) — model `{v['model']}`: {'in order' if v.get('in_order') else 'NOT in order'}", "", v.get("summary", "")]
        if v.get("concerns"):
            out += ["", "Concerns:"] + [f"- {c}" for c in v["concerns"][:8]]
        if v.get("praise"):
            out += ["", "Working well:"] + [f"- {c}" for c in v["praise"][:5]]
        out.append("")
    out += ["## Waiting on Roger (needs-roger)", ""] + ([f"- [{n['repo']}#{n['num']}]({n['url']}) {n['title']}" for n in needs] or ["- none"])
    out += ["", "## Every merged change this week", ""] + ([f"- `{r['kind']}` [{r['repo']}#{r['num']}]({r['url']}) {r['title']} — {ct(r['merged'])}" for r in rows] or ["- none"])
    path = f"02-senate/weekly-evolution/{TODAY}.md"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write("\n".join(out) + "\n")
    with open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a") as f:
        f.write(f"path={path}\nflagged={'true' if flagged else 'false'}\nverdict={verdict}\n")
    print(verdict, path)


if __name__ == "__main__":
    main()
