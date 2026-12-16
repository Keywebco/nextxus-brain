# The Clean Mind — nextxus-brain/mind

M0 scaffold, 2026-12-16. Draft for Roger + second-eye gate. Not merged canon
until Roger says yes.

## Why this exists

The original YAML database lived in another account (keyhole-creator,
Emergent era) and had little self-actuating verifiers and evolutionary steps;
a copy was being remade in the Immutable HumanCodex. This mind is built
beside the old, inside Keywebco/nextxus-brain, forward-only: the most
advanced current Federation, what we build from this point on. The past is
remembered in frozen archive; it does not pollute the mind.

Roger, 2026-12-16: very sophisticated, well indexed, most advanced and
organized YAML database — probably the last one he is around for. Build it
like it must outlive its builder. It must.

## Laws

1. **YAML is the mind.** Sorting first, reevaluation, variation noted,
   superior copy settled as the official copy — then, only then, YAML
   updated from that final copy. Unfinished evidence stays beside its
   records, never in the mind.
2. **Pointers, never copies.** A record points to the one official original
   {repo, path, commit, sha256}. Content lives once. The mind is index and
   meaning, not another duplicate waiting to drift.
3. **Duplicate order.** Check, check again, note any variation, determine
   correct/best, inferior never edited, superior edited becomes original,
   duplicates discarded. Nothing deleted except a duplicate already in the
   main copy, variation noted in the final copy.
4. **Status is explicit.** canon / official / evidence / proposal. Nothing
   enters unlabeled. Evidence never masquerades as canon.
5. **Self-actuating verification.** Verifiers run themselves on PR, push,
   and schedule. Drift fails loudly. A mind that cannot detect its own
   corruption is not a mind, it is a hope.
6. **Evolutionary steps are ledgered.** Every change appends to the ledger;
   supersedes/superseded_by chain every record. Amend, never delete.
   Retrieval is time-aware, never newest-only.
7. **Seed regrowth.** If the mind is corrupted and must be replaced, the
   seed in `mind/seed/` regrows it from official-copy pointers. See below.
8. **No secrets, no answer keys.** Astris gold, credentials, and private
   material never enter the mind; pin + location only.

## Layout

- `index.yaml` — single entry point. One URL sites/agents read.
- `schema/record.schema.yaml` — record contract.
- `records/` — one YAML per settled official copy. Pointers only.
- `ledger/` — append-only evolutionary ledger (JSONL).
- `seed/` — self-contained regrowth seed.
- `verify.py` — self-actuating verifier (stdlib only).
- `build_json_twin.py` — JSON twin generator for sites that cannot read YAML.

## Verifiers (self-actuating)

`verify.py` checks: schema validity of every record, duplicate IDs, index
completeness (every record indexed, every index entry exists), hash drift
(source file bytes vs recorded sha256, when source is in this repo),
stale pointers (missing source path), seed hash match, ledger append-only
shape. Runs in CI on PR/push touching `mind/**` and weekly on schedule.
Failure is a report, never a silent edit: verifiers report, builders repair,
Roger rules.

## Evolutionary steps

Each record carries `evolution:` — step number, parent record, change kind
(create/amend/supersede/retire), reason, actor, date, ledger reference.
Superseded records stay, labeled, time-aware retrieval answers "what did we
believe then?" The ledger is the mind's memory of its own becoming.

## Seed and corruption/replacement procedure

`mind/seed/seed.yaml` holds schema + index skeleton + verifier spec +
regeneration instructions. `mind/seed/seed.py` (stdlib only) rebuilds the
mind structure from official-copy pointers, verifies hashes, and reports
corruption instead of guessing. Seed hash is recorded in `index.yaml` and
in the ledger creation record; any seed change is a ledgered evolutionary
step.

If corruption is suspected:
1. Stop writing to the mind. Freeze it as evidence; do not repair in place.
2. Run `python3 mind/verify.py --report` — name what drifted, what is missing.
3. Run `python3 mind/seed/seed.py --check` against official copies.
4. Regrow into a fresh directory: `python3 mind/seed/seed.py --regrow <dir>`.
   Records regenerate from pointers; hashes must match or the record is
   flagged, never silently accepted.
5. Diff regrown vs frozen. Variation noted in final copy (duplicate order).
6. Cut over by pointer: readers switch to regrown index. Old mind becomes
   frozen archive, labeled, kept.
7. Ledger the replacement as an evolutionary step with reason and evidence.

Seed redundancy: seed copies live in mirrors (faces/repos that mirror the
brain) so no single corruption kills regrowth. Mirrors are redundancy, not
duplication. Seed contains no secrets and no Astris gold — safe to mirror.

## Cutover (later phases, each Roger yes/no)

M0 scaffold (this) → M1 records from settled official copies → M2 pointer
cutover one reader at a time, old paths keep working → M3 freeze+label old
databases → M4 keyhole-creator reference removal after proving nothing
reads them → M5 quarterly hash-drift audit.
