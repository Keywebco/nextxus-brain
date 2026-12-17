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
5. **Verification, honestly labeled.** The verifier is MANUAL today,
   with a workflow template in `mind/ci/`. It becomes self-actuating
   only when that template is installed at
   `.github/workflows/mind-verify.yml` (workflows permission required)
   and demonstrated on PR/push/schedule. Until then nobody may claim
   autonomous verification. Drift fails loudly either way.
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
- `verify.py` — verifier (stdlib only, report-only; manual until CI installed).
- `tests/test_mind.py` — M1 mutation + delete-and-regrow acceptance tests.
- `build_json_twin.py` — JSON twin generator for sites that cannot read YAML.

## Verifier (manual today; workflow template not installed)

`verify.py` (stdlib only, report-only, never edits) enforces: the closed
record schema (required/unknown keys, types, enums including
verifier.result, real dates), the constrained YAML grammar (anything
outside it is rejected, never silently mis-parsed), duplicate IDs, index
completeness both directions with section/kind match, provenance (pinned
commit format + placeholder rejection, url match, working-tree hash, and
in a git checkout the pinned commit must exist and its blob must hash to
the recorded sha256; `--require-git` makes that check mandatory), ledger
hash-chain integrity, index ledger checkpoint, seed fidelity (embedded
records/index/ledger/templates match the live mind), and that the CI
claim in the index matches reality.

Limits, stated plainly: without a git checkout a well-formed but
nonexistent pinned commit cannot be detected offline (`UNVERIFIED-PIN`
warning, never a silent pass). A coordinated rewrite of ledger + index +
seed together is not detectable from inside the branch; that needs an
external anchor (mirror checkpoint, protected branch, commit history).
SHA-256 proves byte consistency, not that wording is correct, a pointer
is authoritative, or an external source is current.

CI: template at `mind/ci/mind-verify.workflow.yml` (fetch-depth 0,
`--require-git`, PR/push on `mind/**` + weekly). NOT installed: the
GitHub App lacks workflows permission (403, 2026-12-16). Installing it
and flipping `index.yaml` `verifiers.ci_status` to `installed` is a
ledgered step for Roger/a builder with permission. Failure is a report,
never a silent edit: verifiers report, builders repair, Roger rules.

## Evolutionary steps

Each record carries `evolution:` — step number, change kind
(create/amend/supersede/retire/regrow), reason, actor, date, ledger
reference that must resolve to an entry listing the record. Superseded
records stay, labeled; time-aware retrieval answers "what did we believe
then?" The ledger is hash-chained: each entry carries `seq`,
`prev_hash`, and `entry_hash` over its canonical JSON; the index records
the checkpoint (entry count + head hash) and the seed embeds the history.
Deleting, rewriting, reordering, duplicating or forging an entry breaks
the chain/checkpoint and fails verification. Every ledger append updates
the index checkpoint in the same change. The ledger is the mind's memory
of its own becoming.

## Seed and corruption/replacement procedure

`mind/seed/seed.yaml` (seed_version 2) embeds the FULL records (every
field, provenance and evolution included), the full ledger history with
its head hash, and the index snapshot — pointers and hashes only, no
content copies, no secrets, no Astris gold. `mind/seed/seed.py` (stdlib
only, self-contained) embeds hash-checked templates of README, schema,
verify.py, build_json_twin.py and the CI template, and regrows a
COMPLETE mind: index.yaml + index.json, schema, verifier, twin, README,
CI template, seed/, records byte-identical to the live records, and the
full ledger history plus one appended regrow entry (chain extended,
index checkpoint updated). `verify.py` fails if the seed drifts from the
live mind, so a stale seed cannot silently lose M1+ records: updating
records/ledger/index without regenerating the seed is a verification
failure by design. Seed and regenerator hashes are recorded in
`index.yaml`; any seed change is a ledgered evolutionary step.

Seed survival: the seed directory (`seed.yaml` + `seed.py`) is the unit
to mirror. Its trusted digest survives loss of the index because the
ledger head and record hashes are inside the seed itself and mirrors
hold independent copies to compare against; a seed whose embedded
ledger chain or record hashes do not verify must not be trusted.
Not recoverable from pointers alone: the official copies themselves
(they must survive in the repo/mirrors), and any record added after the
last seed regeneration. Restoration/cutover is authorized by Roger (or
the Regent under the directives), never by the seed alone.

If corruption is suspected:
1. Stop writing to the mind. Freeze it as evidence; do not repair in place.
2. Run `python3 mind/verify.py --report` — name what drifted, what is missing.
3. Run `python3 mind/seed/seed.py --check` against official copies.
4. Regrow into a FRESH directory:
   `python3 mind/seed/seed.py --regrow <fresh-dir> --source-root <repo>`.
   Regrow refuses a non-empty target and refuses the live mind path;
   `--force-overwrite` exists for a deliberate, named overwrite of a
   non-live target only. Official-copy hashes must match or regrow
   reports drift and exits nonzero; never silently accepted.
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

## External anchor (M1, 2026-12-16)

Checkpoint `mind-anchor/anchor-2026-12-16.yaml` in
`Keywebco/nextxus-archives` (PR #5, merge e82f0fb) pins, outside this
repository, ledger entries=3, head `8fedc37d...`, and the M0 seed /
regenerator hashes at brain commit `8f51ab0`. Run the verifier with
`--anchor-file <checkpoint.yaml>`; CI fetches the checkpoint raw from
nextxus-archives. The anchored ledger prefix must remain exact —
a coordinated rewrite of ledger+index+seed inside this branch fails
against the anchor. New checkpoints are new files, never edits;
entries after a checkpoint are anchored at the next checkpoint.
No reader cutover has happened; scaffold claims stay honestly labeled
until CI is installed and acceptance tests pass in CI.
