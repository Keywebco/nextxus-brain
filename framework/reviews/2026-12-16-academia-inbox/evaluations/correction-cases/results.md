# Public correction-case retrieval probe

Repository: https://github.com/Keywebco/nextxus-brain at `9056c1e6747618499d2756f91423a362eb918b40`.
Cases: **12**; two time points per case, **24 questions**. The file `memory/episodes/` is absent from this public snapshot and contributed no evidence.

## Exact-answer accuracy

| Retrieval | Historical (pre-revision) | Current | All |
|---|---:|---:|---:|
| newest-only | 0/12 | 12/12 | 12/24 |
| time-aware | 12/12 | 12/12 | 24/24 |

## Case-level selections

✓ means retrieved answer exactly matches the case key; parentheses give retrieved case and version.

| Case | Newest: historical | Time-aware: historical | Newest: current | Time-aware: current |
|---|---|---|---|---|
| C01 | ✗ (C01 revised) | ✓ (C01 earlier) | ✓ (C01 revised) | ✓ (C01 revised) |
| C02 | ✗ (C02 revised) | ✓ (C02 earlier) | ✓ (C02 revised) | ✓ (C02 revised) |
| C03 | ✗ (C03 revised) | ✓ (C03 earlier) | ✓ (C03 revised) | ✓ (C03 revised) |
| C04 | ✗ (C04 revised) | ✓ (C04 earlier) | ✓ (C04 revised) | ✓ (C04 revised) |
| C05 | ✗ (C05 revised) | ✓ (C05 earlier) | ✓ (C05 revised) | ✓ (C05 revised) |
| C06 | ✗ (C06 revised) | ✓ (C06 earlier) | ✓ (C06 revised) | ✓ (C06 revised) |
| C07 | ✗ (C07 revised) | ✓ (C07 earlier) | ✓ (C07 revised) | ✓ (C07 revised) |
| C08 | ✗ (C08 revised) | ✓ (C08 earlier) | ✓ (C08 revised) | ✓ (C08 revised) |
| C09 | ✗ (C09 revised) | ✓ (C09 earlier) | ✓ (C09 revised) | ✓ (C09 revised) |
| C10 | ✗ (C10 revised) | ✓ (C10 earlier) | ✓ (C10 revised) | ✓ (C10 revised) |
| C11 | ✗ (C11 revised) | ✓ (C11 earlier) | ✓ (C11 revised) | ✓ (C11 revised) |
| C12 | ✗ (C12 revised) | ✓ (C12 earlier) | ✓ (C12 revised) | ✓ (C12 revised) |

## Method and boundaries

- Two manually selected, verbatim **one-line** passages per chain are indexed, one at the earlier source commit and one at the revised commit; `topic (weighted ×3) + span` is stopword-filtered and ranked by IDF-weighted cosine similarity. One passage is retrieved globally per question. The topic label is attached to **both** versions and contains neither answer nor time.
- Newest-only indexes just the later passage of each case regardless of question time. Time-aware selects the newest passage **available by question time** per topic before ranking. Both use the same ranker and one-passage budget.
- The returned answer is the human-authored `evidence[].answer` paired with that passage. Thus these are **retrieval-plus-oracle-extraction** scores, not a test of generated answers, grounded reasoning, or any production Memory Lattice system. The corpus and its chosen evidence are in-sample; the exact-match result is not a generalization estimate.
- Query time means what was available in a committed public record, not when an unrecorded spoken decision may have happened. In C03 the voice order predates the Nov 22 recording; C11 retains older loose wording even after the precision correction. Dated site status is not evidence of present uptime. Statements about other repositories are taken only as claims recorded in this brain, not independently verified.
- No private accounts or unpublished decision files were used; `memory/episodes/` was not found. The paper below motivates non-destructive versioning and citation-locked evidence, but its published benchmark numbers are **not** compared to this small probe.

Reference: Zhu & Wu, *Agent Zero Memory: Provenance-Aware Long-Term Memory for LLM Agents*, arXiv:2608.29606v1 (2026), https://arxiv.org/html/2608.29606v1 — esp. §3.1 provenance and citation lock, and §3.5 temporal/knowledge-update recall.
