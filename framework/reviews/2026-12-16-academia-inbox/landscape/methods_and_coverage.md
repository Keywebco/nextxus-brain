# Methods, provenance, and coverage

**Snapshot:** 11 December 2026. **Scope:** rapid, purposive research landscape tailored to the six-page NextXus technical whitepaper supplied in `.academia-profile/pdfs/academia-175207904.pdf`.

## 1. Read the architecture before searching
The paper presents philosophical axioms, procedural verification and mirroring, an Agent Zero verification/abstention layer, a Ring of Twelve persona council, a Chamber of Echoes dialogue interface, CEED contextual memory stored in YAML, 33 applications, 70 directives, and a 200-year continuity goal. It reports operational percentages without providing a reproducible experiment, dataset, benchmark, or statistical analysis. Accordingly, the search maps engineering mechanisms and evaluative methods rather than treating it as an empirical consciousness study.

The supplied task dates the paper to 2026. The PDF itself carries a **2025 copyright** and a test referring to **2225**. This difference is preserved: 2026 is the supplied bibliographic year, not a publication date independently established from the PDF.

## 2. Search design and returned coverage
OpenAlex was queried through its dedicated scholarly lookup tool. All main searches applied `from_publication_date:2016-12-11,to_publication_date:2026-12-11`. First-page relevance results only; no exhaustive pagination.

| Code | OpenAlex `search` text | Returned | Reported total matches |
|---|---|---:|---:|
| Q1 | large language model multi agent debate | 25 | 167,767 |
| Q2 | language agents memory reflection | 25 | 186,397 |
| Q3 | human AI complementarity collective intelligence | 10 | 22,091 |
| Q4 | language model uncertainty abstention verification | 10 | 8,253 |
| Q5 | constitutional AI collective alignment | 10 | 12,306 |
| Q6 | consciousness artificial intelligence indicators global workspace | 10 | 2,554 |
| S1 | Generative Agents Interactive Simulacra Human Behavior | 2 | 8,786 |
| S2 | When combinations of humans and AI are useful systematic review meta analysis | 2 | 58,959 |
| S3 | Improving Factuality Reasoning Language Models Multiagent Debate | 2 | 4,462 |
| N1 | human AI agent memory | 5 | 33,745 |

N1 additionally used `type:preprint`, dates 1 January–11 December 2026, and `sort:publication_date:desc`. S1–S3 are targeted seed searches, not additional topical strata. The query log in the workbook records requested page sizes and filters.

**Important:** these are natural-language relevance searches across indexed title, abstract, or full text—not validated Boolean intersections. The very broad total-match counts are search-engine estimates, not counts of relevant research, and are not used as denominators, growth measures, or ranking inputs. There were **101 returned result records before cross-query deduplication and screening** across these ten queries.

An additional works search for `NextXus Consciousness Federation` and an authors search for `Roger Keyserling` returned no matches. This does **not** prove absence from OpenAlex under another spelling or title, nor absence from other indexes.

## 3. Selection and evidence actually read
Retained **30 distinct DOI-bearing works** as a purposive corpus spanning six architectural questions, prioritizing mechanism-level relevance, recognizable architectural anchors, and recent method development. This is not an exhaustive relevance screen with independently replicated eligibility decisions. Three additional distinct records appear only in the newest-preprint watchlist; three of that list's six entries also occur in the 30-work corpus.

Evidence depth:
- Full six-page HumanCodex PDF read.
- OpenAlex metadata used for all 30 selected works: DOI, title, date, work type, citation count, observed author names, and selected keywords.
- OpenAlex abstracts read for *Generative Agents*, *Cognitive Architectures for Language Agents*, *Collective Constitutional AI*, *Know Your Limits*, and *Identifying indicators of consciousness in AI systems*.
- Publisher full text read for Vaccaro, Almaatouq, and Malone's [2024 meta-analysis](https://doi.org/10.1038/s41562-024-02024-1). Its abstract reports 106 experiments and 370 effect sizes, with mean synergy relative to the better individual partner of Hedges' g = −0.23 (95% CI −0.39 to −0.07). These values were read in prose, not extracted from a flattened table.
- Newest-preprint watchlist: indexed metadata only. “Preprint” is the OpenAlex work-type label; it does not establish peer-review status, reliability, or independent verification of the underlying claims.

No outside PDFs were downloaded. The deliverables do not claim a systematic full-text literature review. Citation counts are OpenAlex values; the publisher's citation counter differs and was not substituted.

## 4. Ranking definitions
**Teams.** Thirteen purposively selected, named project/coauthor teams are ranked. These labels are not verified formal laboratory names. Teams without a checked anchor-author affiliation remain in the works table but are not ranked in the 13-team shortlist.

**Recent output:** retained works with OpenAlex publication year 2024, 2025, or 2026 through the search cutoff. Rank teams by (1) recent retained paper count, (2) cumulative citations to those recent papers, (3) cumulative citations to all retained papers. All of the top twelve teams happen to have one recent retained work; their numerical ordering is therefore driven by the second criterion. Stanford's selected anchor paper is from 2023, so it ranks last numerically despite being a close architectural neighbor. This illustrates why sample rank is not scientific quality or collaboration priority.

**Authors:** rank observed author-name records by recent retained work count, then cumulative citations to their retained works. Full counting credits every listed author with each work's full citation count. No fractional counting, self-citation removal, career-wide totals, or field/age normalization. The 197 observed names are not 197 identity-verified people. Name variants and OpenAlex author-ID ambiguity may split or merge people; no speculative cross-name merges were performed. The same displayed Shunyu Yao name was used across two source records with different OpenAlex IDs.

**Institutions:** a deliberately limited proxy, using one selected last-known institution of a team anchor from the OpenAlex author endpoint. These are **not publication-time affiliations or institutional output rankings**. Multiple affiliations were returned for several anchors. Ambiguous Liang–Tu, ChatEval, and Du-team anchors are explicitly flagged and excluded from the institution-proxy ranking. Remaining mappings can still be incomplete or stale. A consortium's anchor institution does not represent all its members.

**Proximity:** independent expert interpretation of correspondence to a named HumanCodex component. “Closest” is not a measured semantic similarity or bibliometric rank.

## 5. Networks and thematic grouping
- **Coauthor edges:** undirected pairs sharing at least one retained work; weight = number of shared retained works. Full edge table is in the workbook. The figure displays a subset of first authors, checked anchor authors, and a few bridging authors to remain legible. Missing display edges do not imply no collaboration elsewhere.
- OpenAlex returned at most 20 author entries for two retained Anthropic works (51 and 36 authors reported). Those lists are explicitly marked incomplete. The coauthor graph and author ranks therefore omit some authors and edges.
- **Keyword edges:** undirected pairs among three selected verbatim OpenAlex keywords per retained work; weight = shared retained work count. No synonym normalization. The figure displays the twelve most frequent selected keywords. This choices-limited network is descriptive; a disconnected term is not proof of intellectual isolation.
- **Six themes:** memory, deliberation, governance, human–AI teaming, verification, and consciousness. They are manually assigned sub-question/method categories, **not automatically discovered communities**. Automated community detection or embedding-based clustering was omitted in favor of a transparent small-sample map.
- **HumanCodex node:** external, sourced from the PDF's copyright credit and confirmed profile identity. Its dashed gold connections are interpretive thematic links. No scholarly coauthorship, citation, endorsement, or collaboration is asserted.

## 6. Trend interpretation
The chart counts only retained works by OpenAlex publication year and assigned theme. Empty early years reflect selection, not absence of relevant literature. Proceedings dates can differ from first preprint dates; OpenAlex dates of 1 January may have year-only resolution. The 2026 collection is incomplete and newest-preprint watchlist-only records are excluded. **Do not infer field growth rates or comparative field size from this chart.**

## 7. Coverage gaps
- No Crossref, Scopus, Web of Science, Semantic Scholar, or exhaustive arXiv cross-check; recent records and metadata may be missing or incorrect.
- English-language query bias; non-English, independent, non-DOI, practitioner, and poorly indexed work may be underrepresented.
- Relevance caps and seed selection favor visible LLM-era work and high-profile papers. Earlier cognitive architectures, distributed cognition, cybernetics, and long-term HCI are not adequately surveyed.
- Affective computing, emotional/causal memory, digital preservation, archival migration, software longevity, decentralized governance, and the 200-year stewardship question need dedicated searches. No claim that these fields are empty is warranted.
- No verification of code releases, actual laboratory membership, recruitment, institutional contact availability, reported performance, or reproduction packages.
- No novelty, priority, patentability, consciousness, or sentience conclusion follows from this landscape.

## Deliverables
- `landscape_memo.md`: one-page-length synthesis (Markdown is reflowable, not fixed-pagination).
- `ranked_research_landscape.xlsx`: ranked teams/authors, institution proxies, source works, newest-preprint watchlist, queries, trend values, and network edges.
- `research_network.png`: selected author network, external HumanCodex placement, and keyword co-occurrence network.
- `trend.png`: retained sample by year and theme.

Each retained work and watchlist entry has a DOI link in the workbook. No representative paper is presented as endorsing HumanCodex.
