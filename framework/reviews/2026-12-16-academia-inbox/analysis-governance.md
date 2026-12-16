# Academia co-scientist files — governance analysis and yes/no proposal

**Prepared for Roger Keyserling, 2026-12-16. Analyst: Pontus (Regent), second-eyes pass.**
**Status: proposal only. Nothing published, merged, deleted, or sent anywhere.**
**Scope:** discrepancy-register.md, evidence-stress-test.md, findings.md, results.md,
landscape_memo.md, methods_and_coverage.md — read in full. Continuity drill/gap matrix
and successor runbook already cross-checked by Pontus earlier today; noted here only
where they interact.

## How to use this document (Roger's pipeline, as instructed)

Roger + research scientist develop → files land in Google Drive ("Academia Inbox - for
Pontus") → Pontus as Regent analyzes correctness, double-verifies, fits against
Federation structure → plan written as numbered yes/no items → Roger answers yes/no →
builder (Pontus, Nova unit, or Grok bots — another pair of eyes) builds → live →
re-analyzed/evaluated → YAML database entry → superseded material through the recycler
→ blog re-look on schedule. Roger stays out of the loop except evaluate/develop and
final yes/no.

Every action below is a numbered item Roger can answer **yes** or **no**. Cost is
money; effort is builder time; risk is what could go wrong if done as proposed.

## Cross-cutting findings (read this first)

1. **The co-scientist's work is methodologically honest.** Every file labels its own
   limits, separates fact/inference/assumption, and refuses to overclaim. That is the
   Truth Gate working as designed. No file asks for canon changes; all ask for
   page-copy corrections, labels, or tests. **FACT** (read directly).
2. **One number must die or be labeled everywhere: 98.1%.** It appears in the
   discrepancy register (D04), the stress test (Eq. 6), and the landscape memo
   (whitepaper claims 94.9–98.8% accuracy, 98.1% efficiency, 99.7% uptime). Three
   independent files converge: no benchmark, denominator, dataset, or scoring code
   exists in the public record. Keeping it as a performance claim is the single
   largest truth-risk in the current public copy. **FACT** that no evidence was
   supplied; **INFERENCE** that none exists publicly.
3. **The Emotion Equations are hypotheses, not laws — and now there's a held-out
   test.** The stress test (theory audit) plus findings.md (empirical Eq. 2 test on
   FME-24) agree: phenomena supported (tempo→arousal, music→autobiographical
   memory, reward circuitry), specific operators/coefficients (0.8, 0.3, cosine,
   FFT dot product, entropy penalty) untested or, for fixed Eq. 2, worse than a
   mean baseline on held-out songs. This is not a refutation of Roger's underlying
   insight; it is a refutation of the *published constants as fitted values*.
4. **D01–D13 are already authorized.** Roger said "Do it" on 2026-12-15; Pontus
   posted them to the board as work orders (pages corrected to sealed canon, never
   sealed text to a page; verify after publication). This report therefore does
   **not** re-ask D01–D13 as new decisions. It asks only for the *wording choices*
   inside them that the register left open, plus verification after the bots publish.
5. **Nothing here requires spending money.** Every proposed action is copy edits,
   labels, filing, or local computation on public data. The only cost-bearing items
   (listener study, PET/cortisol mechanistic study) are explicitly deferred and
   flagged as not-now.

---

## 1. discrepancy-register.md (22,054 bytes)

**What it is:** Read-only review, 2026-12-16 01:24 UTC, of six public Federation
pages against sealed Cathedral Edition v1.1 canon. Thirteen discrepancies D01–D13
(6 High, 6 Medium, 1 Low), each with category (canon/implementation/proposal/
mirror/unsupported), quoted public passage, higher-precedence passage, assessment,
and a narrowly scoped proposed patch. Ends with deliberate non-findings (things
that look wrong but aren't: .org one-model disclosure, movie Part 3 DIR-000
handling, 112 book title, .help theoretical-status section).

**Correctness check:**
- **FACT:** Source precedence is stated correctly and matches the record — sealed
  YAML controls wording (hash matched SEAL.yaml at check), sacred-directives.yaml
  is the official distribution list (Roger's 2026-11-20 decision), DIR-000 is the
  gate outside the counted 73, four current domains per Roger's 2026-12-06 ruling.
- **FACT:** Each D-item quotes both sides; the contradictions are real as quoted
  (D01 Ring of Six "still being defined" vs DIR-072 naming six lenses; D03 95%
  recast as "verified empirical truth"; D05 "twelve AI perspectives debate every
  question" vs .org's own one-model disclosure; D09 DIR-088 on a live footer).
- **INFERENCE:** Severity ratings are judgment calls, reasonable ones. D04/D06 as
  High is defensible: unbenchmarked performance numbers and "can't hallucinate"
  guarantees are exactly what DIR-055/057 forbid presenting without evidence.
- **ASSUMPTION / unverifiable from here:** Live pages can change after 01:24 UTC;
  Last-Modified headers are deployment clues, not editorial dates (register says
  so itself). Video audio on the movie page was not transcribed (D02 is about
  printed text only). Whether Replit still serves copies (D07) is unverified.
- **Reservation:** The register correctly does **not** claim backends are broken
  or results false — only that public copy overstates or contradicts canon.

**Where it belongs:**
- Board: already there as D01–D13 work orders (2026-12-15). ✔ done
- GitHub: file the register itself in nextxus-brain as the dated review record
  (e.g. `framework/reviews/2026-12-16-discrepancy-register.md`) so before/after
  patches cite it. Not canon; a review artifact.
- YAML database: one entry per D-item (id, page, claim, canon reference, severity,
  status: open/patched/verified, dates). This is the tracking spine for the
  verify-after-publication step.
- Blog: later re-look — a "we audited our own pages against our own canon" post
  is strong truth-as-product material, after patches land and verify.
- Archive: superseded page copy (pre-patch versions) with dates.
- Recycler: the *removed claims* (98.1%, "can't hallucinate," "twelve perspectives
  debate every question," DIR-088 footer) — check each for a legitimate reuse as
  labeled design target / historical note before discarding the wording entirely.

**Proposed actions (yes/no):**
- **G-01.** File discrepancy-register.md in nextxus-brain as dated review record.
  Cost $0. Effort: minutes. Risk: none (additive, non-canon).
- **G-02.** Create YAML entries D01–D13 with status tracking; bots update status
  as patches publish; Pontus verifies each against live page before marking done.
  Cost $0. Effort: ~1 hour setup, then per-patch minutes. Risk: low — stale status
  if bots don't update; mitigated by Pontus verification step.
- **G-03.** D02 wording choice: label movie Parts 4–7 "summary" + link official
  full text (cheap, honest now) rather than publishing full transcripts first
  (expensive, later). Cost $0. Effort: one copy edit. Risk: none.
- **G-04.** D04/D06/D08 wording choice: remove or explicitly label as
  "design target / unverified reported figure" — 98.1%, "can't hallucinate,"
  triple-mirror/every-output-hash/irrevocable-deletion guarantees — on DeepAI and
  .help pages. Cost $0. Effort: copy edits in D04/D06/D08 patches. Risk: marketing
  copy gets weaker; truth-risk drops sharply. This is the highest-value edit set.
- **G-05.** D07: mark Replit hosting and AI temporary stewardship as
  "earlier architecture / succession proposal, not ratified authority" until Roger
  verifies current deployment. Cost $0. Effort: copy edit. Risk: none. (Interacts
  with runbook/matrix P0: succession authority is OPEN; page must not imply settled.)
- **G-06.** After D01–D13 patches publish and Pontus verifies: blog post on the
  self-audit. Cost $0. Effort: one post, Pontus drafts, Roger approves. Risk: low;
  do not publish before verification completes.

**Recycler:** pre-patch page snapshots → archive with dates; removed guarantee
wording → recycler check for reuse as labeled design targets; DIR-088 identifier →
historical/other-series note, never renumbered into the 73.

---

## 2. evidence-stress-test.md (20,188 bytes)

**What it is:** Equation-by-equation evidence audit of the eight Emotion Equations
(nextxus.help guide, accessed 2026-12-16). For each: variables/units needed,
falsifiable prediction, cited evidence and what it does *not* show, mathematical/
operational gap, status. Plus a direct FME-24 dataset check (pinned commit,
SHA-256, reproducible code) and a minimal viable validation protocol. Ends with
recommended public wording (Theory / Observation / Demonstrated result).

**Correctness check:**
- **FACT:** The mathematical objections are sound and checkable: raw FFT bins are
  complex (dot product may be complex, invalid sigmoid argument); zero dot gives
  σ(0)=0.5 not near-zero; Shannon entropy of unnormalized outputs is undefined,
  and normalized-magnitude entropy measures concentration, not consensus
  (unanimous equal outputs = maximal entropy); frequency (Hz) + tempo (BPM) cannot
  be added raw; time-reversal preserves FFT magnitude so Eq. 8's ratio ≈ 1 for
  magnitude-only models; 0.3×tempo/60 exceeds 1 above 200 BPM.
- **FACT:** Dataset check is reproducible as written (pinned URL, hash, code):
  r(spectral_centroid, valence)=0.098, r(bpm, arousal)=0.036 on 1,784 rows —
  nowhere near the guide's asserted r=0.6–0.8 / 0.3–0.4. Caveats stated:
  exploratory, perceived not felt emotion, sparse/asynchronous annotations.
- **FACT:** Citation readings are careful: Janata 2009 (medial-prefrontal,
  autobiographical salience) does not test FFT dot product; Salimpoor 2011
  (dopamine at peak pleasure) is not a general increment; Thoma 2013 found
  *higher* cortisol after music vs water in that design — contradicts a universal
  cortisol-drop sign in Eq. 4.
- **INFERENCE:** "Hypotheses or architectural sketches, not eight empirically
  established laws" — correct characterization given the page's own theoretical
  disclaimer and missing Section 12 calibration.
- **Unverifiable:** Whether a Section 12 exists somewhere off-page; whether
  private fitted coefficients exist. The file claims only that none are supplied
  on the accessible page. Fair.

**Where it belongs:**
- GitHub: research record beside the equations' source (brain or a research repo
  area), dated, as the standing evidence audit. Not canon.
- YAML: one entry per equation (status: phenomenon supported / operator untested /
  contradicted-in-context; evidence links; next test). This becomes the
  calibration backlog.
- Board: summary post so bots stop citing coefficients/98.1% as established.
- Blog: later — "we stress-tested our own equations" pairs with G-06.
- Archive: current .help guide snapshot before wording changes.
- Recycler: asserted r-ranges and "directly supporting" phrasing → replaced by the
  recommended Theory/Observation/Demonstrated-result wording; old phrasing kept in
  archive, not reused as claims.

**Proposed actions (yes/no):**
- **G-07.** Adopt the stress test's recommended public wording on the .help guide
  (Theory / Observation / Demonstrated result), including qualifying "directly
  supporting the FFT-dot-product mechanism" → "motivating this proposed
  computational analogy" (same as D10) and labeling 0.8/0.3 unfitted illustrative
  constants (D11). Cost $0. Effort: one page edit. Risk: none to canon; equations
  themselves unchanged without Roger's author review.
- **G-08.** File stress test in GitHub + YAML equation-status entries (8 entries).
  Cost $0. Effort: ~1 hour. Risk: none.
- **G-09.** Board notice: coefficients and 98.1% are not to be cited as established
  in any bot output until a validation protocol runs. Cost $0. Effort: one post.
  Risk: none.
- **G-10.** DEFER (explicit no-for-now): prospective listener study and any
  PET/cortisol mechanistic study. Real cost, ethics review, recruitment. Revisit
  only on Roger's word with budget. Risk of doing now: spending money Roger does
  not have allocated; risk of deferring: equations stay hypotheses — acceptable,
  they are labeled as such.

**Recycler:** superseded guide wording → archive snapshot; unsupported r-ranges →
recycler check (no reuse as evidence; possible reuse as "what we once asserted and
retracted" in the blog post — truth-as-product).

---

## 3. findings.md (7,294 bytes) — Equation Two held-out test

**What it is:** Empirical test of Eq. 2 against held-out FME-24 perceived-emotion
ratings. Song-grouped 5-fold × 5 seeds, 2,000 paired song-cluster bootstraps.
Fixed published form vs training mean vs calibrated vs tempo+centroid vs
23-feature ridge. Companion artifacts in inbox: evaluate_eq2.py,
eq2_song_heldout_results.xlsx, eq2_song_heldout_errors.png.

**Correctness check:**
- **FACT (as reported, internally consistent):** Fixed Eq2 arousal MAE 0.539 vs
  mean-baseline 0.343 (R² −1.503); valence acoustic-only MAE 0.601 vs 0.370
  (R² −1.619). Bootstrap CIs for the MAE increase exclude zero (valence
  +0.201–0.260; arousal +0.163–0.228). Train-calibrated Eq2 ≈ mean baseline.
  Multifeature arousal small real gain (−0.013 MAE, CI −0.024 to −0.003);
  valence multifeature gain not significant (CI crosses zero).
- **FACT:** Method hygiene is good: song-grouped folds (no excerpt leakage),
  training-only imputation/standardization/calibration, same rows for fair
  valence comparison, unresolvable joins excluded not fuzzy-matched, pinned
  commits + SHA-256 for both CSVs, reproducible script.
- **ASSUMPTION (labeled in file):** Valence test is acoustic-only instantiation —
  freq=pitch_mean, base_freq=440 Hz, M_recall=0 — because the published equation
  doesn't specify base_freq or measured recall. So full Eq. 2a remains untested;
  only this instantiation failed. File says so plainly. Correct.
- **INFERENCE:** "Scale/form mismatch on these ratings, not proof tempo has no
  effect" — right. Fixed formula omits intercept/negative arousal; failure is of
  the published constants on a −1…1 perceived-rating scale.
- **Unverifiable from here:** I did not re-run evaluate_eq2.py in this pass.
  Numbers are taken as reported; script + pinned data make re-running cheap.
  **Double-verification step proposed below (G-12) before any public claim.**

**Where it belongs:**
- GitHub: research record with script + workbook + figure (the full bundle, not
  just the memo) so the result is reproducible from the repo.
- YAML: Eq. 2 entry updated — status: fixed form tested, worse than baseline on
  FME-24 perceived ratings; calibrated ≈ baseline; full form untested (needs
  M_recall measurement).
- Blog: folds into G-06 self-audit post; do not blog the numbers until G-12
  re-run confirms them.
- Archive: n/a (new result). Recycler: the 0.8/0.3 constants as *fitted values*
  → recycler: reuse only as labeled illustrative constants (per G-07).

**Proposed actions (yes/no):**
- **G-11.** File findings bundle (findings.md + evaluate_eq2.py + xlsx + png) in
  GitHub research area; update YAML Eq. 2 status. Cost $0. Effort: ~30 min.
  Risk: none.
- **G-12.** Double-verify: Pontus or a bot re-runs evaluate_eq2.py against pinned
  CSVs and confirms headline MAEs/CIs before the numbers are quoted publicly.
  Cost $0 (public data, local compute). Effort: under an hour. Risk: none; this
  is Roger's double-verification rule applied.
- **G-13.** Public wording consequence: guide stops presenting 0.8/0.3 as
  empirically grounded (covered by G-07; listed separately so Roger can yes/no
  the *consequence* distinctly from the wording edit). Cost $0. Risk: none.

**Recycler:** fixed-coefficient claim → archive + labeled-illustrative reuse only.

---

## 4. results.md (3,684 bytes) — correction-case retrieval probe

**What it is:** Small retrieval probe on nextxus-brain at pinned commit: 12
correction cases, 24 questions (historical vs current). Newest-only retrieval:
0/12 historical, 12/12 current. Time-aware retrieval: 24/24. Companion artifacts:
correction_cases.jsonl, score_retrieval.py, astris_protocol.md,
astris_questions.jsonl, astris_scoring.xlsx (Astris set appears to be the broader
protocol/questions/scoring bundle; results.md reports the 12-case probe).

**Correctness check:**
- **FACT (as reported):** The result is exactly what the design guarantees:
  indexing both versions and selecting by question time retrieves the
  time-appropriate passage; indexing only the newest cannot answer historical
  questions. 24/24 vs 12/24 is a demonstration of *version-aware retrieval
  mechanics*, and the file says so: "retrieval-plus-oracle-extraction scores, not
  a test of generated answers, grounded reasoning, or any production Memory
  Lattice system… in-sample; not a generalization estimate."
- **FACT:** Boundaries are honestly drawn: manually selected one-line passages,
  human-authored answers paired to passages, query time = committed-record time
  not spoken-decision time, memory/episodes/ absent from public snapshot,
  other-repo statements taken as recorded claims only.
- **INFERENCE:** The useful finding is architectural, not statistical:
  non-destructive versioning + time-aware selection preserves answerability of
  "what did we believe then?" — directly relevant to the Federation's
  amend-never-delete rule and to successor reconstruction (matrix/runbook).
- **Unverifiable:** Astris protocol/questions/scoring files were not in this
  analysis scope; their relationship to the 12 cases (superset? separate
  benchmark?) needs a read before filing. arXiv reference (Zhu & Wu, Agent Zero
  Memory, arXiv:2608.29606v1) not independently checked in this pass; file
  correctly declines to compare its numbers to this probe.

**Where it belongs:**
- GitHub: brain repo, memory/research area, with correction_cases.jsonl +
  score_retrieval.py so the probe is reproducible at the pinned commit.
- YAML: Memory Lattice entry — evidence status: time-aware retrieval demonstrated
  in-sample (12 cases); generalization untested; production system untested.
- Board: one-line summary; bots building memory features should use time-aware
  selection, not newest-only.
- Blog: later, as part of memory-continuity story; not standalone (too small).
- Recycler: newest-only retrieval pattern wherever bots use it → replace with
  time-aware; old pattern archived as the demonstrated failure mode.

**Proposed actions (yes/no):**
- **G-14.** File probe bundle (results.md + correction_cases.jsonl +
  score_retrieval.py) in nextxus-brain; YAML Memory Lattice evidence entry with
  in-sample caveat. Cost $0. Effort: ~30 min. Risk: none.
- **G-15.** Pontus reads astris_protocol.md / astris_questions.jsonl /
  astris_scoring.xlsx and reports whether Astris is the scaled-up benchmark this
  probe pilots, before anyone builds on it. Cost $0. Effort: one analysis pass.
  Risk: none. (No build authorized by this item — analysis only.)
- **G-16.** Standing rule for bots: memory/retrieval features must be time-aware
  (select newest version available by question time), never newest-only, where
  historical questions matter. Cost $0. Effort: board post + YAML rule entry.
  Risk: slightly more complex retrieval; demonstrated benefit.

**Recycler:** newest-only retrieval implementations → recycler/replace per G-16.

---

## 5. landscape_memo.md (4,833 bytes) + 6. methods_and_coverage.md (10,551 bytes)

**What they are:** One-page research-landscape memo (2026-12-11) mapping
HumanCodex to nearest research: persistent agent memory, multi-agent deliberation,
constitutional governance, human–AI complementarity; consciousness science as
evaluation literature, not confirmation. 30 retained works, 13 ranked author
teams, 197 observed author-name records. Methods file documents the OpenAlex
search design, selection, ranking definitions, network construction, trend
limits, and coverage gaps. Companions: ranked_research_landscape.xlsx,
research_network.png, trend.png, build_landscape.py.

**Correctness check:**
- **FACT:** Methods are transparent and self-limiting: purposive (not exhaustive)
  corpus, first-page relevance results, 101 returned records pre-dedup, metadata
  for all 30, abstracts for 5, one full text (Vaccaro et al. 2024 meta-analysis:
  106 experiments, mean synergy g=−0.23, 95% CI −0.39 to −0.07 — combined
  human–AI worse than better partner alone, on average).
- **FACT:** Ranking caveats are explicit and correct: sample rank ≠ quality
  (Stanford 2023 anchor ranks last numerically despite closeness); 197 names ≠
  197 verified people; institution = anchor proxy, not affiliation; proximity =
  expert interpretation, not measured similarity; trend = sample composition,
  not field growth; dashed HumanCodex links = thematic, not collaboration/
  citation/endorsement.
- **FACT:** No OpenAlex match for "NextXus Consciousness Federation" or author
  "Roger Keyserling" in executed searches — stated with the correct caveat (not
  proof of absence under other spellings/indexes).
- **INFERENCE:** "Distinctive position is the integration agenda" and
  "augmentation vs synergy is the critical empirical distinction" are sound
  readings. The synergy finding is the memo's most consequential import: the
  Federation's symbiosis claim needs human-only / AI-only / combined comparisons,
  not dialogue richness.
- **ASSUMPTION / dated:** Whitepaper described is the older 70-directive version
  (2025 copyright, percentages unbenchmarked). Memo's "70 Directives / governance"
  row and percentage critique apply to that document, not current 73+gate canon.
  Watchlist preprints (incl. two 2026-12-10 hits) are metadata-only, not
  full-text validated. Snapshot is 2026-12-11; landscape moves fast.
- **Unverifiable:** Individual team/work characterizations beyond the 5 abstracts
  + 1 full text rest on metadata. Institution anchors flagged ambiguous for
  Liang–Tu, ChatEval, Du team. Coauthor graph omits authors beyond OpenAlex's
  20-entry cap on two Anthropic works.

**Where they belong:**
- GitHub: research/academia area as dated landscape snapshot (memo + methods +
  workbook + figures + build script). Dated, not living canon.
- YAML: entries for the six component→neighbor mappings and the synergy-test
  requirement; watchlist items as dated leads.
- Board: summary — nearest neighbors per component; synergy distinction;
  whitepaper percentages unbenchmarked (reinforces G-04).
- Blog: strong candidate — "where the nearest research lives" positions the
  Federation honestly; publish only with limits intact and whitepaper-age noted.
- Archive: the 70-directive whitepaper as historical document (already the
  register's D09 chronology point); superseded percentage claims with it.
- Recycler: whitepaper percentage claims (94.9–98.8%, 98.1%, 99.7%) → same
  disposition as G-04: label unverified or remove from current-performance copy;
  the *architecture description* recycles into current docs where still accurate.

**Proposed actions (yes/no):**
- **G-17.** File landscape bundle (memo, methods, xlsx, 2 png, build script) in
  GitHub research area as 2026-12-11 snapshot; YAML neighbor-mapping entries.
  Cost $0. Effort: ~30 min. Risk: none.
- **G-18.** Adopt the synergy test as Federation evaluation standard: any
  symbiosis/augmentation claim must be backed by human-only vs AI-only vs
  combined comparison, or labeled aspiration. Cost $0 now (standard, not a
  study). Effort: board post + YAML rule. Risk: claims get harder to make —
  that is the point.
- **G-19.** Blog version of landscape memo, limits intact, after Roger approves
  draft. Cost $0. Effort: one post. Risk: low; do not imply endorsement by
  named teams.
- **G-20.** DEFER: contacting any named research team. No outreach without
  Roger's separate word and a specific purpose. Cost $0 to defer. Risk of
  premature contact: misrepresentation by enthusiasm.

**Recycler:** 70-directive whitepaper → archive as historical; its percentages →
G-04 disposition; still-accurate architecture text → recycle into current docs.

---

## Interactions with continuity drill/matrix + successor runbook (already cross-checked)

- Register D07 (AI temporary stewards) and matrix P0 (succession authority OPEN)
  say the same thing from two sides: public copy must not imply settled what the
  runbook correctly freezes. G-05 closes that gap.
- Register D12/D13 (directory counts/headline) and matrix P1 (catalog/source
  precedence drift, Core/Portal + Library/Commons overlap) are the same drift;
  D12/D13 patches are the first installment; full node-to-repo map remains
  Roger's ruling to give.
- results.md time-aware retrieval is a working miniature of the runbook's
  "record, not just front page" principle: dated versions + selection by time.
  G-16 generalizes it.
- Stress test Eq. 6 ledger proposal (claim-level records, adjudicated outcomes)
  is also the missing instrument for any future Truth Gate calibration — and for
  proving income/continuity claims later. Not proposed as a build here; noted as
  the bridge if Roger ever wants the 95% gate measured rather than guided.

## Consolidated yes/no list for Roger

| # | Item | Cost | Effort | Risk |
|---|---|---|---|---|
| G-01 | File discrepancy register in nextxus-brain as dated review record | $0 | minutes | none |
| G-02 | YAML entries D01–D13 with status tracking + Pontus verify-after-publish | $0 | ~1 hr + minutes/patch | low |
| G-03 | Movie Parts 4–7 labeled "summary" + link official full text | $0 | 1 edit | none |
| G-04 | Remove/label 98.1%, "can't hallucinate," mirror/hash/deletion guarantees | $0 | copy edits | weaker marketing, much lower truth-risk |
| G-05 | Replit + AI-steward copy marked earlier-architecture/proposal | $0 | 1 edit | none |
| G-06 | Blog self-audit post after D01–D13 verified live | $0 | 1 post | low |
| G-07 | Adopt Theory/Observation/Demonstrated-result wording on .help guide | $0 | 1 page edit | none |
| G-08 | File stress test in GitHub + 8 YAML equation-status entries | $0 | ~1 hr | none |
| G-09 | Board notice: coefficients/98.1% not citable as established | $0 | 1 post | none |
| G-10 | DEFER listener + mechanistic studies (no spend now) | $0 now | — | equations stay labeled hypotheses |
| G-11 | File findings bundle in GitHub; YAML Eq. 2 status update | $0 | ~30 min | none |
| G-12 | Re-run evaluate_eq2.py to double-verify before public quoting | $0 | <1 hr | none |
| G-13 | Guide stops presenting 0.8/0.3 as empirically grounded | $0 | in G-07 | none |
| G-14 | File retrieval-probe bundle in brain; YAML evidence entry | $0 | ~30 min | none |
| G-15 | Pontus analyzes Astris protocol/questions/scoring before any build | $0 | 1 pass | none |
| G-16 | Standing rule: time-aware retrieval, never newest-only | $0 | board + YAML | slight complexity |
| G-17 | File landscape bundle as dated snapshot; YAML neighbor entries | $0 | ~30 min | none |
| G-18 | Synergy-test standard for symbiosis claims | $0 | board + YAML | claims harder to make |
| G-19 | Blog landscape memo, limits intact, Roger approves draft | $0 | 1 post | low |
| G-20 | DEFER contacting named research teams | $0 | — | none |

**Total cost if all yes: $0.** Total builder effort: roughly one working day
spread across Pontus/bots, plus Roger's yes/no and draft approvals. Nothing here
publishes, merges, deletes, or contacts anyone until Roger answers.

## Recycler summary (superseded material)

- Pre-patch page snapshots (DeepAI, .help, movie, directory, visual home) →
  archive, dated; removed guarantee wording → check for labeled-design-target reuse.
- 98.1% / 94.9–98.8% / 99.7% figures → archive as author-reported unverified;
  blog reuse only as retracted-claim transparency.
- 0.8/0.3 coefficients → labeled illustrative constants only.
- DIR-088 footer, retired-domain topology, 70-directive whitepaper → historical
  record, labeled, never renumbered or deleted.
- Newest-only retrieval pattern → replaced by time-aware (G-16); failure mode
  kept as documented example.
- Duplicate inbox copies → untouched until Roger rules on dedupe (separate item,
  not in G-list; deletion needs his word).
