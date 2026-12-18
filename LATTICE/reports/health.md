# Federation health report

Checked: 2026-12-18 20:40 UTC

33 of 36 checks passed.

## Problems

- **Commons front door** (https://keywebco.github.io/nextxus-humancodex/): missing: The Living Library
- **Living Library** (https://keywebco.github.io/nextxus-humancodex/library/): missing: Support the Living Library
- **Sim server** (https://nextxus-sim-api.onrender.com/docs): HTTP 503 (expected 200)

## All checks

| Check | Kind | Result | Seconds |
|---|---|---|---|
| Commons front door | site | PROBLEM | 0.2 |
| Living Library | site | PROBLEM | 0.1 |
| Library data (volume 1) | site | OK | 0.2 |
| Core page | site | OK | 0.2 |
| Command page | site | OK | 0.3 |
| Portal | site | OK | 0.3 |
| Agent Zero | site | OK | 0.3 |
| Research hub | site | OK | 0.2 |
| Recycler | site | OK | 0.3 |
| Archives | site | OK | 0.3 |
| Senate | site | OK | 0.2 |
| Chat | site | OK | 0.3 |
| Tools | site | OK | 0.2 |
| Blog | site | OK | 0.2 |
| Process | site | OK | 0.2 |
| YAML | site | OK | 0.3 |
| Music | site | OK | 0.2 |
| Build website | site | OK | 0.2 |
| Build Sim | site | OK | 0.2 |
| Build Nova | site | OK | 0.3 |
| Course hub | site | OK | 0.3 |
| Roger Keyserling | site | OK | 0.2 |
| Sovereign tools | site | OK | 0.2 |
| God's Eye | site | OK | 0.3 |
| Shared Mind (Sim) | site | OK | 0.2 |
| Ask and council server | server | OK | 0.1 |
| Command page server (the lock must answer 401 with no key) | server | OK | 0.1 |
| Sim server | server | PROBLEM | 0.1 |
| Roger Sim server | server | OK | 0.1 |
| Relay server | server | OK | 0.1 |
| Gatekeeper | server | OK | 0.2 |
| Gumroad: Support the Living Library | money | OK | 0.5 |
| Gumroad: Scholar's Ledger | money | OK | 0.6 |
| Gumroad: Ascendence | money | OK | 0.2 |
| Gumroad: Gravity of Us | money | OK | 0.2 |
| Gumroad: Sovereign Token | money | OK | 0.2 |

**What the kinds mean:** *site* is a web page that must answer and hold the words it should; *server* is a program that must answer (the command page's lock must answer 401 with no key); *money* is a Gumroad listing that must still be live; *watch only* is a site we monitor but never edit.

A free server that was asleep is retried before it counts as a problem. A page that answers 200 is also checked for a phrase it must contain and for known damage.
Only next-xus.net, next-xus.org, next-xus.info and next-xus.biz are Federation sites (Roger, 2026-12-06). The former Emergent-era sites are no longer watched.

**The receipt:** [what this costs, measured and estimated, dated](cost.md). **The seal check:** [the daily check of the sealed rules](latest.md). **The front door:** https://keywebco.github.io/nextxus-humancodex/
