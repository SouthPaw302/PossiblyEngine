# Step 25 — state and evidence contract

Implementation reference: `possibly/`, Python standard library only, no network calls. This is an application contract, not a physics or solver certification. Step 26 adds solver verification; no UI, remote dataset intake or deployment yet.

## Canonical representation

All six record kinds are strict objects `{"schema":"possibly.record.v1","kind":...,"body":...}`. Identity is `sha256:` plus SHA-256 of canonical bytes: sorted Unicode code-point keys, ASCII JSON escaping, compact separators, no Unicode normalization, array order retained, integers limited to JavaScript safe range, no floats/NaN/Infinity/duplicate keys/surrogates. Exact decimal quantities use normalized decimal strings (e.g. "0", "-2.5", "0.001"; no exponents, trailing fractional zeros, negative zero). This deliberately specified Python reference encoding is not RFC 8785. Other languages consume and verify canonical bytes rather than assume their native JSON encoder produces identical bytes. Bounds on record size, nesting, reference lists and finite domain sizes. Rational/complex/vector and arbitrary-dimensional unit support remain for future adapters; scalar fields represent coordinate components explicitly.

## Record kinds

| Kind | Function |
|---|---|
| source | Explicit origin (empirical/synthetic/authored/computed), locator/revision, content digest, UTC retrieval, rights and attribution; held source metadata may be stored but cannot support evidence. |
| frame | Named axes and units, handedness, definition, epoch/time scale or explicit null. No implicit conversions. |
| space | Frame reference, named scalar variables with unit and finite/interval/unbounded domain, versioned generator and predicate descriptors, optional prior/likelihood, explicit finite search budget. Descriptors are inert, not executable code. |
| evidence | Observation, derived, estimate, proposal, unknown; origin, variable, value, uncertainty, source/parent references, methods and model metadata. Origin inherited, not asserted from appearance. |
| state | Immutable snapshot of evidence references, selected in-domain assignments, parent, timestamp. Conflicting observations retained; assignments are choices, not solver-certified answers. Branching replaces destructive undo. |
| render | Separate immutable artifact and renderer configuration receipt tied to exact snapshot; cannot become evidence merely by referencing it. |

Observation may cite empirical or synthetic direct sources only. Authored and computed sources remain distinct from measured data. Derivation/proposal/estimate requires lineage and method; estimate includes declared prior and likelihood and explicit coverage (null means unknown). Proposal/unknown parents cannot be promoted into derived/estimate; estimate lineage cannot become exact derivation. Unknown is null, not zero. Observations outside a candidate domain remain valid evidence (potential contradiction); selecting them as in-domain assignments is rejected. An uncertainty descriptor is exact/unknown/stddev/interval, not independent proof of measurement accuracy. Explicit units and frames must match; conversion is a future adapter responsibility. Research-allowed disposition is caller-provided, not independent legal authorization; release policy remains separate.

## Storage and migration

SQLite user_version=1, transactional initialization from empty database only, reject unknown versions/layout. Single-writer atomic ordered batches, content-addressed idempotence, append-only update/delete triggers including recursive triggers for REPLACE. Reads check hash and canonical bytes; audit revalidates all records, prior-reference ordering and SQLite integrity. Store has separate render write method and read-only renderer view; ordinary evidence append cannot write renders and render receipts cannot be evidence sources. This is a trusted application boundary, not an OS security sandbox or protection from an attacker with unrestricted file/DDL access. No authentication, multi-user isolation, remote workers or backups yet.

Explicit migration from the historical `research/experiments/integration.py` synthetic v0 range-observation shape only; raw input digest, 16 scalar observations, six legacy output proposals (fit and posterior means with preserved uncertainties), one snapshot. Unknown v0 formats fail closed. Legacy output is not automatically certified. Original research files and native v0 consumer unchanged.

Run from root: `python -m tools.verify_contract`. CI uses two Python versions, runs 48 tests each, compares byte-identical migration artifacts and independently replays them. Expected behavior: canonical roundtrip, duplicates/nonfinite/invalid frame/unit/license/digest rejection, null versus zero, source origin and inference lineage guards, contradiction retention, branching/history, transaction rollback, idempotence, render isolation, tamper detection, version and legacy migration. No general scientific truth, full cross-language, database threat model or production performance claim.

Status: VERIFIED run 48249668042, 96 tests across two Python versions and independent 26-record replay. See docs/evidence/step-25.md. Step 26 implements the separate solver API.
