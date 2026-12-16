# Academia co-scientist data & code — analysis and yes/no proposal

**Prepared 2026-12-16 for Roger Keyserling. Scope:** data/code files in `~/workspace/academia-inbox/unique/` only. **No code was run.** Code was read for safety; datasets were sampled and counted; workbooks inspected by sheet names; images opened and read.

**Pipeline this follows (Roger's instruction, 2026-12-16):** correctness checked → double-verified → fit in structure → plan → Roger yes/no → build/merge/publish only after yes → YAML database entry → recycler for anything superseded. Roger evaluates/develops and gives final yes/no; he is not in the file-handling loop.

## Bottom line first

- **Nothing here is malicious.** No credentials, no destructive operations, no hidden network calls in any of the three scripts. One script (`evaluate_eq2.py`) downloads two pinned, hash-verified CSVs from a public GitHub repo if run without local paths — that is declared in its docstring and is the only network activity in the set.
- **The science is honest and mostly self-limiting.** Each piece states its own boundaries plainly (oracle extraction, acoustic-only Eq. 2, curated-not-census landscape, reviewer-only gold answers). The main risks are not safety risks; they are **overclaim risks if published without those boundaries attached**, and **answer-key leakage** if the Astris gold data is published where a tested system can read it.
- **Two hard flags:** (1) `astris_questions.jsonl` + `astris_scoring.xlsx` contain gold answers — **never publish in a place Astris/the Library system under test can retrieve**, or every future test is void. (2) `build_landscape.py` and `evaluate_eq2.py` **overwrite their output files in place** when run; run only in a copy/sandbox, never beside the archived originals.

---

## Item by item

### 1. `astris_protocol.md` (6,365 B)
- **What:** Administration protocol for a source-grounded question test of the Galactic Library ("Astris"), pinned to `Keywebco/nextxus-humancodex` commit `cc0826dd…` (read 2026-12-16). Defines sufficient/withheld/conflicting/intrinsic-unknown conditions, scoring, and interpretation limits. Adapted from Deswal, "EviScope," GroundLM 2026 — adaptation credited, benchmark numbers explicitly not copied.
- **Correctness:** Internally consistent with the JSONL (verified counts below). Correctly warns that a live webpage test cannot truly withhold evidence if the system searches the whole Library, that no paid Astris endpoint was called, and that poems are creative records, not verified history. 2100 poem flagged as imagined.
- **Reservations:** Protocol is only valid against the pinned commit; any Library revision requires revalidating every quote/line index before reuse (protocol itself says this). Commit pin and 4,300-entry manifest claim were not independently re-fetched in this pass — second verification step before first use.
- **Destination:** Repo (evaluation harness, e.g. nextxus-brain `evaluations/astris/` or Library repo `tests/`) + YAML entry pointing to it. Blog-safe in summary form after first run; protocol itself is internal method, publishable as method note once test exists.
- **Recycler:** Superseded protocol versions archived, never deleted.

### 2. `astris_questions.jsonl` (128,350 B, 42 lines)
- **What:** 42 questions, 7 per volume × 6 volumes; 30 collection-answerable + 12 genuinely-unanswered-in-poem; variants total **72 cases** (30 sufficient, 18 withheld, 12 conflicting, 12 intrinsic-unknown); 11 version-sensitive. Each carries gold answer (reviewer-only), exact quoted span, 1-based line numbers, source file/URL/JSON pointer at the pinned commit, and synthetic counterclaim fixtures explicitly labeled "deliberately fabricated; never cite as an authentic poem."
- **Correctness (verified by count):** 42 unique IDs; volume split 7/7/7/7/7/7; variant counts match protocol exactly (30/18/12/12 = 72); version-sensitive count 11 matches. Sampled head (V1-Q01–Q03) and tail (V6-Q06–Q07): spans, gold answers, expected actions coherent; unknown cases genuinely unanswered in the quoted span.
- **Reservations:** Quote/line accuracy against the pinned repo files not re-fetched in this pass — required double-verification before first administration. Synthetic counterclaims are safe **only while labeled**; any export that strips `source_kind`/`provenance` fields creates fake-poem text that could be quoted as real. Gold answers in the same file as questions = answer key leakage risk (see flag above).
- **Destination:** **Private evaluation repo/folder only** (not public GitHub, not the Library site, not any corpus Astris retrieves from). YAML entry records existence, commit pin, and location — **not** the gold content. Never blog the questions/answers before a run; after a run, publish aggregate scores only.
- **Recycler:** When Library revises, old question set archived with its commit pin; new set versioned, not overwritten.

### 3. `astris_scoring.xlsx` (39,526 B)
- **What:** Scoring workbook, 4 sheets: *Score responses, Answer key, Paired diagnostics, Rubric and provenance.* Per protocol, all respondent/reviewer input fields blank; 72 case rows join to JSONL by `question_id` + S/W/C/U suffix.
- **Correctness:** Sheet names match protocol. Cell contents/formulas not audited in this pass (names/sizes only, per scope) — formula audit is a pre-use verification step.
- **Reservations:** Contains an *Answer key* sheet — same leakage rule as the JSONL. Formulas un-audited; do not trust computed joint-success until a second pair of eyes checks the formulas against the rubric.
- **Destination:** Private evaluation folder beside the JSONL. YAML pointer only.
- **Recycler:** Filled scoring sheets from each run archived as dated evidence; blank template kept pristine (work on copies).

### 4. `correction_cases.jsonl` (31,082 B, 12 lines)
- **What:** 12 time-aware correction cases (C01–C12) from `nextxus-brain` public history: each has earlier vs revised evidence spans at named commits, correct-as-of answer, current answer, revision reason, authority (several are Roger's own voice rulings, e.g. RULING-2026-11-20-001/002/004), supersession type. Topics: Muse/Pontus identity, Chief of Staff role, Regent office, Emergent stack, retired domain, Render deploys, Gravity of Us title, invocation spelling, advisor PR workflow, blog evolution criterion, never-erase vs never-destroy, citation provenance.
- **Correctness:** Sampled C01–C03, C11–C12: spans quoted with commit/line/URL, answers follow from spans, ambiguity labels honest (order-vs-record time, legacy wording persists). Consistent with known record (Regent, Chief of Staff, no-delete precision correction).
- **Reservations:** "Current answer" is current as of snapshot commit `9056c1e…`; brain moves, so cases age. Evidence is one selected line per state — a probe corpus, not the full record. Contains governance history that is already public in the repo; no private data seen in samples.
- **Destination:** Repo (nextxus-brain `evaluations/correction-cases/` or Memory Lattice test fixtures) + YAML entry. Blog-safe: this is a good public story ("the Federation tests whether its memory answers as of the right date") once results are framed with limits.
- **Recycler:** Superseded cases kept as historical fixtures; new cases appended with new snapshot commit, old ones never edited to match new truth (that would destroy the test).

### 5. `score_retrieval.py` (7,793 B, 129 lines)
- **What:** Stdlib-only lexical retrieval probe over `correction_cases.jsonl`: TF-IDF-style cosine over `topic×3 + span`, compares newest-only vs time-aware retrieval at historical and current time points, writes `results.md`.
- **Safety (read, not run):** No network, no credentials, no subprocess/eval/exec, no deletes. Only write is `OUTPUT.write_text(...)` to argv[2] or `results.md` beside the script — **overwrites that file**. Reads argv[1] or the JSONL beside it. Safe to run in a sandbox copy.
- **Correctness:** Logic matches its stated method; topic label attached to both versions (no answer/time leakage into index); oracle-extraction boundary stated in docstring and output. Companion `results.md` already in the inbox reports time-aware 24/24 vs newest-only 12/24 — **in-sample, oracle extraction, 12 hand-built cases: a demonstration that time-filtering matters, not a benchmark.** Must never be quoted as "Memory Lattice accuracy."
- **Reservations:** Hardcoded "current" time `2026-12-16T19:11:00Z`; reruns later should update it or results silently age. Exact-match scoring is brittle by design (fine for a probe).
- **Destination:** Repo beside correction cases + YAML entry. Blog: method + framed result only.
- **Recycler:** Old `results.md` outputs archived dated before any rerun overwrites.

### 6. `evaluate_eq2.py` (14,751 B, 293 lines)
- **What:** Song-held-out evaluation of Emotion Equation 2 against FME-24 film-music emotion ratings: 5 seeds × 5 song-grouped folds, training-mean/single/two-feature/multifeature ridge baselines, Eq2 fixed-acoustic and train-calibrated forms, song-cluster bootstrap CIs (2,000 draws), writes workbook + PNG beside itself.
- **Safety (read, not run):** **Only network activity in the set:** if CSV paths not supplied, `urllib.request.urlretrieve` downloads two pinned CSVs from `raw.githubusercontent.com/rubycrocker/FME-24-dataset` at a fixed commit, then SHA-256-verifies them (also verifies supplied local copies). No credentials, no uploads, no deletes, no eval/exec/subprocess. Writes overwrite `eq2_song_heldout_results.xlsx` and `eq2_song_heldout_errors.png` beside the script. Dependencies: numpy, pandas, scipy (declared; not actually imported), scikit-learn, matplotlib, openpyxl.
- **Correctness:** Method is sound and unusually careful: song-grouped folds with leakage assertions, train-only imputation/scaling/calibration, paired song-cluster bootstrap, explicit alias handling, hard failure on unexpected join coverage (1,775 rows/419 excerpts). Companion `findings.md` result: fixed Eq2 acoustic MAE 0.601 valence / 0.539 arousal vs training-mean 0.370 / 0.343 — **the published fixed coefficients do not predict these ratings; calibrated form ≈ mean baseline.** Valence test is acoustic-only (`base_freq=440` assumed, `M_recall=0`) because the published equation doesn't specify either — script and findings both state this is **not** a test of the full valence equation.
- **Reservations:** Do not publish "Eq. 2 fails" or "Eq. 2 works" from this alone: arousal form is directly tested and fails on scale/form; valence form is untestable as published until `base_freq` and `M_recall` measurement are defined. Dataset is perceived-emotion annotations, not felt affect or neural response; audio licensing unclear (script downloads features/metadata only, no audio — correct).
- **Destination:** Repo (research/evaluations, with findings) + YAML entry recording result + boundary. Blog/Academia: publishable as honest negative/calibration result **with** the acoustic-only boundary in the same breath; this strengthens, not weakens, the Emotion Equations paper trail.
- **Recycler:** If Eq. 2 is revised (defined `base_freq`, measured recall term), this evaluation is archived as the pre-revision baseline; rerun is a new dated result, not an overwrite.

### 7. `eq2_song_heldout_results.xlsx` (9,196 B) + `eq2_song_heldout_errors.png` (189,543 B)
- **What:** Workbook sheets: *Held-out metrics, MAE vs training mean, Join and coverage.* PNG (opened): two-panel MAE dot/CI chart, valence 265 songs/1,700 rows, arousal 269 songs/1,775 rows; Eq2 fixed acoustic clearly worst (~0.60/~0.54), all else clustered ~0.33–0.37; footnote carries the acoustic-only boundary.
- **Correctness:** Chart consistent with `findings.md` numbers. Workbook cells not audited (scope); chart is the publishable face.
- **Reservations:** Chart without its footnote/boundary text becomes an overclaim in either direction — always publish together.
- **Destination:** Repo with script/findings; PNG blog/Academia-ready with caption. YAML pointer.
- **Recycler:** Regenerated versions dated; do not overwrite archived result.

### 8. `build_landscape.py` (27,119 B, 178 lines)
- **What:** Builds the human–AI research landscape deliverables from a **hardcoded, hand-transcribed 30-work corpus** (OpenAlex metadata, 11 Dec 2026): ranked groups/authors/institution proxies, trend chart, co-authorship + keyword network, 10-sheet workbook. Outputs to relative folder `co-scientist-outputs/Map Human–AI Research Groups/`.
- **Safety (read, not run):** No network (all data embedded), no credentials, no deletes, no eval/exec/subprocess. Creates output directory (`mkdir(parents=True, exist_ok=True)`) relative to **current working directory** — run from the wrong place and it scatters a folder; overwrites `trend.png`, `research_network.png`, `ranked_research_landscape.xlsx` in that folder. Dependencies: pandas, numpy, matplotlib, openpyxl.
- **Correctness:** Corpus is purposive/curated, and the script + workbook notes say so repeatedly: not a census, not field growth, institution = anchor proxy, groups = manual team labels, two author lists truncated, HumanCodex node external with dashed thematic (not collaboration) links. One data wart, handled transparently in-code: A-Mem's OpenAlex ID was wrong in transcription; script replaces it with DOI key and comments why. Citation counts are 11-Dec snapshot values.
- **Reservations:** Hand-transcribed metadata = transcription-error risk per row; spot-check DOIs/titles before any public use. Rankings are sample ranks, never "top groups in the field." Several 2026-dated preprints are metadata-only, peer review not established (labeled as such).
- **Destination:** Repo (research/landscape) as reproducible build script + YAML entry. Outputs blog/Academia-ready **with** caveats attached.
- **Recycler:** Each refresh is a new dated snapshot; old corpus/workbook archived, script versioned.

### 9. `ranked_research_landscape.xlsx` (53,923 B), `trend.png` (105,996 B), `research_network.png` (447,579 B)
- **What:** Workbook 10 sheets (*Ranked groups, Author ranks, Institution proxies, Selected works, Newest preprints, Queries, Trend counts, Coauthor edges, Keyword edges, Read me*). Trend PNG (opened): stacked bars 2017–2026, n=30, footer "NOT a field-wide growth estimate" — honest; visual still *looks* like growth, caption must travel with it. Network PNG (opened): author co-authorship ring + keyword graph, Roger/HumanCodex star center with dashed gold thematic links, footer states dashed ≠ collaboration, expert-coded colors, truncated author lists.
- **Reservations:** Network image is the highest overclaim risk in the set if cropped/shared without footer — it visually implies centrality/collaboration that the data does not show. Publish only whole, with caption. Workbook cells not audited (scope).
- **Destination:** Repo + blog/Academia with captions; YAML pointer.
- **Recycler:** Dated snapshots archived on refresh.

---

## Cross-cutting reservations (double-verification still owed)

1. Astris quote/line spans vs pinned commit `cc0826dd…` — re-fetch and verify all 72 cases before first administration.
2. Workbook formulas (`astris_scoring.xlsx` joint-success/diagnostics) — audit against rubric before trusting computed scores.
3. Landscape corpus transcription — spot-check DOIs, citation counts, author lists against OpenAlex before public use.
4. Eq2 numbers — already internally consistent (script ↔ findings ↔ chart); independent rerun in sandbox is the second verification, only on Roger's yes (it downloads two CSVs).
5. Nothing in this set is canon. All of it is evaluation/research material; YAML entries must label it as such (proposal/evidence, not directive).

## Numbered yes/no actions for Roger

Effort = builder time; risk = what goes wrong if done carelessly.

1. **Archive this set as-is** in Drive/repo research folder with this analysis attached; duplicates in inbox to recycler review (no deletion without separate word). Effort: small. Risk: low.
2. **Astris test set to private evaluation folder** (JSONL + scoring workbook + protocol), never public, never in Astris-retrievable corpus; YAML entry records pin + location only. Effort: small. Risk: **high if done wrong** (answer-key leakage voids the test forever); low if private.
3. **Verify Astris spans** against pinned commit (all 72 cases) + audit scoring formulas, second pair of eyes, before any administration. Effort: medium. Risk: low; skipping it risks a void test.
4. **Run the Astris protocol** against a constrained harness (not live paid endpoint without separate word on cost). Effort: medium. Risk: medium (cost if live endpoint; leakage if harness can read gold).
5. **Correction cases + `score_retrieval.py` into nextxus-brain evaluations**, YAML entry, results framed as in-sample probe. Effort: small. Risk: low; overclaim risk only if framed as benchmark.
6. **Blog post: time-aware memory probe** (12 cases, why answering "as of when" matters), boundaries in the post. Effort: small–medium. Risk: low.
7. **Eq2 evaluation into research repo with findings + chart**, YAML entry recording fixed-form failure + valence untestable-as-published. Effort: small. Risk: low internally; medium if published without boundary.
8. **Publish Eq2 result** (blog/Academia) as honest calibration/negative result with acoustic-only boundary attached. Effort: medium. Risk: medium (misreading as "equations disproven" or hiding it as embarrassment — both wrong; truth is the product).
9. **Define Eq. 2 valence terms** (`base_freq`, measured `M_recall`) so the full equation becomes testable; then rerun as new dated evaluation. Effort: medium–large (design decision is Roger's/scientist's). Risk: low; this is the real fix the evaluation points to.
10. **Landscape outputs to repo + YAML**, images published only whole with captions/footers. Effort: small. Risk: medium if network image cropped/shared bare.
11. **Blog/Academia landscape piece** ("where HumanCodex meets the field") using memo + trend + network with caveats. Effort: medium. Risk: low–medium (sample-rank overclaim if caveats dropped).
12. **Sandbox reruns for double-verification** (`score_retrieval.py` offline; `evaluate_eq2.py` with its two pinned CSV downloads; `build_landscape.py` in a copy folder) and diff outputs against archived originals. Effort: medium. Risk: low in sandbox; **never run beside originals** (in-place overwrite).

**Must not be executed/published as-is:** Astris gold data anywhere retrievable by the system under test; any script run in the archive folder (overwrite); Eq2 chart or landscape network image without boundary caption; retrieval-probe 24/24 quoted as production accuracy; landscape ranks quoted as field rankings.
