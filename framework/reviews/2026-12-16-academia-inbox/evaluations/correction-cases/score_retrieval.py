#!/usr/bin/env python3
"""Small lexical retrieval probe on the public correction-cases JSONL.

Usage: python3 score_retrieval.py [correction_cases.jsonl] [results.md]
No third-party dependencies; no remote requests. The answer field attached to a
retrieved evidence span is an oracle extraction, NOT an LLM-generated answer.
"""
import collections
import datetime as dt
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
SOURCE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'correction_cases.jsonl'
OUTPUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / 'results.md'
rows = [json.loads(line) for line in SOURCE.read_text().splitlines() if line.strip()]
if not rows or len({x['id'] for x in rows}) != len(rows):
    raise ValueError('Expected nonempty corpus with unique case ids')


def timestamp(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


STOP = set('the a an and or of to in on for by with is was were what did at as from do does had has have which how when where about that this its it not yes no recorded question time case public repo'.split())


def terms(s):
    return [t for t in re.findall(r'[a-z0-9]+', s.casefold()) if t not in STOP]


# Index exactly two selected passages per case. The topic is a fixed subject
# label, not a time or answer label, and appears in both historical and revised
# candidates. No question text or gold answer is included in the search index.
docs = []
for row in rows:
    for e in row['evidence']:
        docs.append({'id': row['id'], 'state': e['state'], 'topic': row['topic'],
                     'text': (row['topic'] + ' ') * 3 + e['span'], 'answer': e['answer'],
                     'time': timestamp(e['commit_time']), 'url': e['url']})
assert len(docs) == 2 * len(rows)
N = len(docs)
frequency = collections.Counter(token for d in docs for token in set(terms(d['text'])))
idf = {token: math.log((N + 1) / (count + 1)) + 1 for token, count in frequency.items()}


def vector(text):
    counts = collections.Counter(terms(text))
    return {token: (1 + math.log(count)) * idf.get(token, math.log(N + 1) + 1)
            for token, count in counts.items()}


def cosine(a, b):
    num = sum(value * b.get(token, 0) for token, value in a.items())
    norm_a = math.sqrt(sum(value * value for value in a.values()))
    norm_b = math.sqrt(sum(value * value for value in b.values()))
    return num / (norm_a * norm_b) if norm_a and norm_b else 0.0


for d in docs:
    d['vector'] = vector(d['text'])


def retrieve(question, at, mode):
    # A version-aware retriever filters out passages not yet committed. A
    # newest-only retriever keeps only the latest selected state of each topic.
    candidates = []
    for row in rows:
        versions = [d for d in docs if d['id'] == row['id'] and
                    (mode == 'newest-only' or d['time'] <= at)]
        if versions:
            candidates.append(max(versions, key=lambda d: d['time']))
    query = vector(question)
    return max(candidates, key=lambda d: (cosine(query, d['vector']),
                                           d['time'], d['id']))


records = []
for row in rows:
    for period, at, gold in (
        ('historical', timestamp(row['question_time']), row['correct_as_of_answer']),
        ('current', timestamp('2026-12-16T19:11:00Z'), row['current_answer']),
    ):
        # Current time is the conversation's supplied evaluation time, later
        # than the pinned public HEAD. Historical questions use commit time.
        for mode in ('newest-only', 'time-aware'):
            best = retrieve(row['question'], at, mode)
            records.append({'id': row['id'], 'period': period, 'mode': mode,
                            'correct': best['answer'] == gold,
                            'retrieved_case': best['id'], 'state': best['state'],
                            'evidence': best['url']})


def stat(mode, period):
    items = [r for r in records if r['mode'] == mode and r['period'] == period]
    return f"{sum(r['correct'] for r in items)}/{len(items)}"


def cell(rowid, period, mode):
    r = next(x for x in records if (x['id'], x['period'], x['mode']) == (rowid, period, mode))
    return ('✓' if r['correct'] else '✗') + f" ({r['retrieved_case']} {r['state']})"

out = ['# Public correction-case retrieval probe', '',
       f"Repository: https://github.com/Keywebco/nextxus-brain at `{rows[0]['snapshot_commit']}`.",
       f"Cases: **{len(rows)}**; two time points per case, **{2 * len(rows)} questions**. The file `memory/episodes/` is absent from this public snapshot and contributed no evidence.",
       '', '## Exact-answer accuracy', '',
       '| Retrieval | Historical (pre-revision) | Current | All |', '|---|---:|---:|---:|']
for mode in ('newest-only', 'time-aware'):
    all_items = [r for r in records if r['mode'] == mode]
    out.append(f"| {mode} | {stat(mode,'historical')} | {stat(mode,'current')} | {sum(r['correct'] for r in all_items)}/{len(all_items)} |")
out += ['', '## Case-level selections', '',
        '✓ means retrieved answer exactly matches the case key; parentheses give retrieved case and version.', '',
        '| Case | Newest: historical | Time-aware: historical | Newest: current | Time-aware: current |',
        '|---|---|---|---|---|']
for row in rows:
    i = row['id']
    out.append(f"| {i} | {cell(i,'historical','newest-only')} | {cell(i,'historical','time-aware')} | {cell(i,'current','newest-only')} | {cell(i,'current','time-aware')} |")
out += ['', '## Method and boundaries', '',
        '- Two manually selected, verbatim **one-line** passages per chain are indexed, one at the earlier source commit and one at the revised commit; `topic (weighted ×3) + span` is stopword-filtered and ranked by IDF-weighted cosine similarity. One passage is retrieved globally per question. The topic label is attached to **both** versions and contains neither answer nor time.',
        '- Newest-only indexes just the later passage of each case regardless of question time. Time-aware selects the newest passage **available by question time** per topic before ranking. Both use the same ranker and one-passage budget.',
        '- The returned answer is the human-authored `evidence[].answer` paired with that passage. Thus these are **retrieval-plus-oracle-extraction** scores, not a test of generated answers, grounded reasoning, or any production Memory Lattice system. The corpus and its chosen evidence are in-sample; the exact-match result is not a generalization estimate.',
        '- Query time means what was available in a committed public record, not when an unrecorded spoken decision may have happened. In C03 the voice order predates the Nov 22 recording; C11 retains older loose wording even after the precision correction. Dated site status is not evidence of present uptime. Statements about other repositories are taken only as claims recorded in this brain, not independently verified.',
        '- No private accounts or unpublished decision files were used; `memory/episodes/` was not found. The paper below motivates non-destructive versioning and citation-locked evidence, but its published benchmark numbers are **not** compared to this small probe.',
        '', 'Reference: Zhu & Wu, *Agent Zero Memory: Provenance-Aware Long-Term Memory for LLM Agents*, arXiv:2608.29606v1 (2026), https://arxiv.org/html/2608.29606v1 — esp. §3.1 provenance and citation lock, and §3.5 temporal/knowledge-update recall.', '']
OUTPUT.write_text('\n'.join(out))
print(f'Wrote {OUTPUT}: historical newest-only {stat("newest-only","historical")}, time-aware {stat("time-aware","historical")}; current newest-only {stat("newest-only","current")}, time-aware {stat("time-aware","current")}')
