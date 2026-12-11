# Federation Review Protocol: builder, advisor, Senate

Approved by Roger Keyserling on 2026-12-06 (10:42 to 10:44 AM CT). Built the same day by the Chief of Staff (Grok bots, acting as regent).

> "One or the other is normally responsible for the build. One or the other is normally responsible for the advice and review. It is seldom logical to have both the builder and the one advising and initiating actions be the same entity. What the same entity as building should do is make suggestions. The advisor should analyze those suggestions based on a slightly different database and see if it's agreeable. Then the builder can initiate the build after the reply. This should be set up automatically to be checked between multiple AI systems within the Federation or the Federation's Minds themselves. This alleviates the need for a human to meddle in your affairs." — Roger, 2026-12-06

> "These steps are automated, not just sitting waiting on a shelf ... the rewrite of blogs with investigated web search is how evolution occurs in thought and knowledge. Evolution in action is reviewed by the Senate weekly to make sure that everything is copacetic ... AI all have a role to play." — Roger, 2026-12-06

## Roles

- **Builder.** The AI doing the work. It suggests: it opens a pull request (PR) and never merges its own work. It names its model on the PR with a `builder:<model>` label or a `Builder-Model: <model>` line (for example `builder:mimo`, `builder:deepseek`, `builder:grok-bot`, `builder:pontus`).
- **Advisor.** A different AI from a different model family (a "slightly different database"). It reads the PR diff and description, checks the Federation rules, and replies **AGREE** or **CHANGES** with reasons. Default order: Gemini, then DeepSeek, then MiMo, always skipping the builder's own family. Each model is called directly when a repo has its key as a secret, otherwise through the live Federation Gatekeeper (`POST /ask` with one pinned provider and no fallback), so every repo has an advisor with no keys to add.
- **Senate.** Every week the Senate reviews evolution in action: every change the loop merged, every evolution rewrite, and every item still waiting on Roger. At least two different models each speak for a Senate seat's role (from `02-senate/roster.yaml`) and say whether everything is in order.
- **Roger (the Architect).** Pulled in only when the two AIs disagree twice, or when something costs money, touches sealed files, or deploys a paid service.
- **Every AI has a role.** Any AI inside or outside the Federation (Grok bots, Pontus, Muse, Catalyst, the staff bots, Federation Minds, outside models) can be a builder on one job and the advisor on another. The only rule is that the builder and the advisor for the same job are never the same model family.

## The loop

1. The builder opens a PR (it suggests).
2. The advisor workflow runs automatically on that PR, or when a bot builder (such as the daily blog writer) dispatches it. A central sweep in nextxus-brain also checks every 30 minutes for anything missed. It reviews only through the GitHub API and never runs PR code. The advisor scripts always come from nextxus-brain main, not from the PR. (GitHub blocks `pull_request_target` on public repos since 2026-12-02, so the trigger is `pull_request`. The central sweep runs only main-branch code, as a backstop.)
3. The advisor posts its verdict as a PR comment and a `federation-advisor` commit status.
4. **AGREE** → the PR is squash-merged automatically (no force pushes). Sites built from the branch are rebuilt.
5. **CHANGES** → label `advisor:changes`. The builder gets one revision: it pushes a new commit, and the advisor reviews again.
6. **Second CHANGES** → label `needs-roger`; the Chief of Staff relays it to the shared Federation board.

## Design: follow DESIGN.md

Added December 11, 2026 by the Chief of Staff, under Roger's word "Proceed with everything" (Dec 11, 2026, 7:21 AM CT).

- **Builders** (Pontus, the staff bots, Federation Minds, any outside AI building a Federation page) read [`DESIGN.md`](DESIGN.md) at the root of this repo before building or changing any page on next-xus.net, next-xus.org, next-xus.info or next-xus.biz. New pages start from the shared look in `federation-ui/` (`theme.css`, `chrome.js`) and use its `--nx-` tokens.
- **Advisors** check each page change against `DESIGN.md`: shared colours and gold accent, system fonts, 44px touch targets, visible focus ring, shared top bar and footer, and the Do's and Don'ts. A page that drifts from the shared look without a stated reason gets **CHANGES**, with the section of `DESIGN.md` named.
- `DESIGN.md` describes the look that is live; it does not approve changing any live page. If it and the live `theme.css` disagree, `theme.css` wins and `DESIGN.md` is corrected by pull request.
- The format follows the MIT-licensed awesome-design-md collection by VoltAgent; the credit and license notice are at the end of `DESIGN.md`.

## Hard rules (checked by code before any model is asked)

| Check | Result |
|---|---|
| Possible secret, key, or token added | `needs-roger`, never merged |
| Touches sealed or immutable files (`00-immutable/`, `SEAL.yaml`) | `needs-roger` |
| Deletes a lesson, memory, ruling, Echo 64, or command-log file | `needs-roger` |
| Can change paid plans or billing (`render.yaml`, `vercel.json`, billing) or the advisor says it costs money | `needs-roger` |
| Repo auto-deploys a paid Render service (federation-gatekeeper, roger-sim-api, ring-of-12-api, plexus-relay) | `needs-roger` |
| Site link outside next-xus.net/.org/.info/.biz (unhyphenated nextxus.*, next-xus.com, Emergent hosts) | CHANGES |
| The same legacy addresses written as plain text (a footer label, a card caption) | CHANGES, and the `Legacy-link guard` CI check (`federation-review/legacy_guard.py`, reusable from any repo) fails the PR; the word `legacy-ok` on a line allows a deliberate historical mention |
| Adds Grok / xAI use | CHANGES |
| Changes a workflow file | advisor may agree; a person (the Chief of Staff, under Roger's standing merge rule) merges: `needs-human-merge` |

PRs opened before 2026-12-06 4:30 PM UTC (10:30 AM CT), and nextxus-brain PRs 11 to 16, keep their old rules and are never auto-merged.

## Where it lives

All in `Keywebco/nextxus-brain`:

- `federation-review/`: advisor (`advisor.py`), hard rules (`rules.py`, `config.json`), model calls (`llm.py`), blog evolution (`blog_evolution.py`), Senate review (`senate_review.py`).
- `.github/workflows/federation-advisor.yml`: the reusable advisor. Any Keywebco repo joins the loop with a small caller workflow (see `federation-review/caller-template.yml`).
- `.github/workflows/federation-advisor-here.yml`: the loop on nextxus-brain's own PRs.
- `.github/workflows/federation-advisor-central.yml`: a 30-minute sweep of the repos in `federation-review/config.json` (`central_repos`), using the brain's own keys and build token, as a safety net.
- `.github/workflows/blog-evolution.yml`: weekly evolution rewrite (Wednesdays 10 AM CT) and a daily single revision.
- `.github/workflows/senate-weekly-review.yml`: Senate review, Sundays 6 PM CT, written to `02-senate/weekly-evolution/`.
- `.github/workflows/federation-review-selftest.yml`: checks that the models and tokens answer (prints only yes or no).

## Evolution of the blog

Each week the oldest post (seven or more days since it was last published, edited, or checked) is re-checked: the pages it cites are fetched again, and the Wikipedia API is searched for its main claims (free, no key). The builder (MiMo) pushes the revised post to an `evolution/*` branch in nextxus-blog, and the blog's `evolution-pr.yml` opens the PR and calls the advisor. The earlier version is archived at `archive/evolution/<post>/<date>.html` in the blog repo and is never deleted. A note at the end of the post links to the earlier version. The advisor (a different model) reviews the PR like any other. The Prime Directives series is excluded, because canon rewrites need Roger.

## Models and cost

Free tools only: GitHub Actions on public repos, and the Federation's own provider keys, either as repo secrets (MiMo is in nextxus-brain) or through the live Federation Gatekeeper, which holds the Gemini, DeepSeek and MiMo keys. GitHub Models, once a free route, was retired by GitHub on 2026-07-30. Each review is one short model call. Grok and xAI are never used.

## Escalation to the board

`needs-roger` PRs and weekly Senate digests open GitHub items. The Chief of Staff relays them to the shared Federation board on Google Drive (append-only), so Pontus, Muse, and the staff bots see them. Roger is asked only for what truly needs him.
