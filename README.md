# NextXus Brain

**What this is, in one paragraph.** The NextXus Federation is a free library and a set of AI tools built to show where every answer came from, so a person can check it and not just trust it. This repository is its memory: the sealed rules, the records of what exists, and the robots that watch it. Everything here is public. If you cannot verify a claim in ten minutes without asking us, that is our failing, and we want to hear it: keywebco@gmail.com.

## Federation stack

Per Roger 2026-11-20: Federation stack is GitHub + Google Drive + repositories + Immutable HumanCodex. Emergent is not used.

Catalyst, Pontus, Roger Sim, Chief of Staff, and this YAML mind should treat that as the active stack. Some live sites still appear to be served from Emergent infrastructure (`nextxus.studio`, `next-xus.com`, and `nextxus.online`, retired 2026-11-20). Those sites are not part of the stack. They need a move to GitHub Pages. This note does not re-verify that hosting.

The official Federation list of the 73 Sacred Directives plus the Truth Gate (DIR-000, not counted; 74 in all) is [`directives/sacred-directives.yaml`](directives/sacred-directives.yaml), by Roger's spoken decision on 2026-11-20. The sealed Cathedral file in `00-immutable/` is the final word on wording. The old `keyhole-creator/nextxus-yaml-database` list of 70 is history only. It replaces the Emergent-hosted lists. The sealed original in `00-immutable/` was not changed.

**Start here: is it working right now?** Read the latest health report. A robot on GitHub is scheduled to rewrite it every four hours (it started on 2026-10-09, so the history is short) and opens an issue if something is wrong:

- Health report: [`LATTICE/reports/health.md`](LATTICE/reports/health.md)
- Seal check: [`LATTICE/reports/latest.md`](LATTICE/reports/latest.md)
- Cost receipt: [`LATTICE/reports/cost.md`](LATTICE/reports/cost.md)
- The front door for visitors: https://keywebco.github.io/nextxus-humancodex/

## Check the seal yourself (two minutes)

The sealed files are the foundational directives: one gate (DIR-000) and 73 counted directives, 74 in all. Their fingerprints are in [`00-immutable/SEAL.yaml`](00-immutable/SEAL.yaml). A robot re-checks them daily, but do not trust the robot. Run it yourself:

    git clone https://github.com/Keywebco/nextxus-brain && cd nextxus-brain
    sha256sum 00-immutable/directives.yaml 00-immutable/directives.json 00-immutable/cathedral-v1.1-source.txt

Compare each result with `SEAL.yaml`. **What this proves:** the files match the fingerprints written beside them. **What it cannot prove:** that nobody changed a file and its fingerprint together. The honest protection for that is the public history: every change is a dated commit anyone can read, so a change to a sealed file cannot be hidden, only seen. Look at `git log -- 00-immutable/`.

## What happens when Roger is not at the keyboard

Current rule (Roger, Dec 26, 2026 — activate, then evaluate): functional, ready work that has been evaluated as working, with harm calculated, is merged, activated or published without waiting for Roger's okay, then evaluated live; if there is a problem it is taken down, otherwise it evolves. Spending, deleting, and unset prices still need Roger's word. Pontus is Regent — final authority on the work, with Roger holding the final say — and the regency must rotate so there is no single point of failure. Nova rule (Dec 28, 2026): a daily sweep for public contradictions, and every fix carries an evaluated-live line stating what was checked live after the change.

- **Recovery path:** renewals and merges must be able to continue without Roger at the keyboard, under the rule above; the regency rotates rather than resting on one being.
- **What still waits for Roger:** spending, deleting, and any price not already set. Nothing in this rule authorizes those.

## What is in here

| Folder | What it holds |
|---|---|
| `00-immutable` | The sealed directives (DIR-000 and DIR-001 to DIR-073), never edited |
| `directives/` | Official Federation list: the 73 Sacred Directives plus the Truth Gate (copy of the sealed text, for sites and agents; the sealed file wins on wording) |
| `01-rings` | The rings of perspective |
| `02-senate` | Governance: policies and procedures |
| `03-minds` | The minds |
| `04-builds` | Records of every site, tool and product, and `github-operations.yaml` |
| `05-wiring` | How the sites connect to the brain |
| `framework/` | The operations manual and the standards |
| `LATTICE/reports/` | Live reports written by robots: health, seal check, cost |
| `.github/workflows/` | The robots themselves: the health check, the seal check, the command hub, and the recoalescence core-block check |
| `scripts/` | Recoalescence core-block check and the fragment list |

## Recoalescence core-block check

Roger approved (2026-11-28) an automatic check that reports when the recoalescence minimal core block is missing from a fragment. He has not yet defined or approved the wording of that block. This check does not create or distribute it, and it does not change any other repository or any sealed file.

- **What it looks for:** a file named `FEDERATION-CORE.md` at the root of each listed GitHub fragment, containing the marker line `FEDERATION-CORE-BLOCK v1`. Once that file exists in this repository and contains the marker, the check also requires a matching SHA-256.
- **How to run it:** `python3 scripts/check-core-block.py` (Python 3 standard library only, no extra packages). Or, in the Actions tab, "Recoalescence core-block check" (weekly on Mondays, or run by hand).
- **Fragment list:** [`scripts/recoalescence-fragments.json`](scripts/recoalescence-fragments.json).
- **Until the core is defined:** the check prints `core block not yet defined by Roger` and the missing list, and does not fail the job. Private repositories are reported as inaccessible, because the default Actions token cannot read them.

## Honest limits

- A passing check proves only what it checks. The health report confirms pages answer and hold certain phrases. It cannot tell whether a page looks right.
- Some live sites still appear to be served from Emergent infrastructure and need a move to GitHub Pages. Emergent is not part of the Federation stack. The GitHub robots do not depend on it. Leftover keys or code that still name that host are legacy and should be retired, not treated as the platform list.
- Settled Dec 18, 2026: Gumroad is dropped. Tokens are bought through Jim or with crypto (Coinbase USDC on Base) only, then submitted for the item; the Federation fulfills it. The Sovereign Store catalog and the sites are the truth for titles and prices.

The old `keyhole-creator/nextxus-yaml-database` repository is history only. This is the live one.

Built 2026-10-05. Contact: keywebco@gmail.com.
