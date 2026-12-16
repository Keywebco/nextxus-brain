# Academia inbox review records — 2026-12-16

**Status: evidence / proposal records. NOT canon.** Filed 2026-12-16 under
Roger-approved proposal groups A/B/C (items A1, A5, C1, C5 filing, C6 filing,
C8 filing). Nothing here rewrites sealed canon, renumbers directives, or
deletes anything. YAML status entries: `status.yaml` in this directory (beside records
until D-items close and final official copy settles — Roger YAML order
Dec 16: YAML is the mind, unfinished evidence stays out) and
`04-builds/standing-rules-2026-12-16.yaml` (Roger-approved final rules
belong in the mind).

## Contents
- `discrepancy-register.md` — D01–D13, public pages vs sealed canon
  (read-only review, 2026-12-16 01:24 UTC). Statuses tracked in YAML;
  all open at filing, verify-after-publish still owed.
- `evidence-stress-test.md` — eight Emotion Equations evidence audit:
  hypotheses/architectural sketches, not established laws.
- `proposal-2026-12-16.md`, `analysis-governance.md`,
  `analysis-data-code.md` — the proposal Roger approved and its analyses,
  filed as record.
- `landscape/` — 2026-12-11 research-landscape snapshot (memo, methods,
  build script). Purposive sample of 30 works; sample ranks are not field
  rankings; dashed HumanCodex links are thematic, not collaboration,
  citation, or endorsement. See `landscape/CAPTIONS.md`.
- `evaluations/correction-cases/` — 12-case time-aware retrieval probe.
  **In-sample probe with oracle extraction** (time-aware 24/24 vs
  newest-only 12/24); not a benchmark, not production Memory Lattice
  accuracy, not a generalization estimate.
- `evaluations/eq2/` — Eq. 2 held-out test on FME-24 perceived ratings.
  Fixed published form worse than training-mean baseline (arousal MAE
  0.539 vs 0.343; valence acoustic-only 0.601 vs 0.370). Full valence
  equation **untestable as published**: `base_freq` and measured
  `M_recall` unspecified. Independent rerun still owed before public
  quoting of numbers.

## Binary artifacts — pending upload (connector is UTF-8 only)
The GitHub snapshot connector accepts UTF-8 text only, so the five binary
artifacts below could not be pushed in this commit. They are recorded here
with SHA-256 so the later upload can be verified byte-for-byte. Do not
regenerate them beside the archived originals (scripts overwrite outputs
in place); upload the archived files themselves.

| File | Bytes | SHA-256 |
|---|---:|---|
| landscape/ranked_research_landscape.xlsx | 53923 | 388db3164969cc2cd13ae2d219203208b4bd4c434d24d5956d0c52df22c30c32 |
| landscape/trend.png | 105996 | 4f050f18c0f403e47e1c040319e0966e1256902a7827aa5427353d7bddb54fa8 |
| landscape/research_network.png | 447579 | 73d05d4a1c5179af582b867772ac0c2ea5d06e095846fbcf69d35400d4314fc4 |
| evaluations/eq2/eq2_song_heldout_results.xlsx | 9196 | 7e2e22fd2231e4869d3a7b701931d053d3d33e037a7cc2068698ccfc9a6208c6 |
| evaluations/eq2/eq2_song_heldout_errors.png | 189543 | 35445eb9f13c7aa8c395b3557c537ab2d6f65510aa178832d287581e8a7db3b5 |

## Astris
Gold evaluation data is **not** in this public repository and must never
be placed where the system under test can retrieve it. YAML records only
the corpus pin and that the gold set is held in a private evaluation
location outside this repo.
