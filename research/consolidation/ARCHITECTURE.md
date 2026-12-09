# Step 24 — architecture decision record

Baseline: `72e1a9f67b517a9d4683a69bdc6cee24c6b1b93b`. Research scope 1–23: 22 bounded verified, 1 owner-deferred (9). This is a decision record, not implementation approval or production validation. Evidence index locks repository blobs, records 22 rechecked historical run receipts (20 success, 2 failure), and distinguishes inventory-only evidence. The two failed runs are retained for Gaia history; successful component jobs do not make the aggregate runs successful. Other historical failed attempts are preserved in domain evidence but not exhaustively recounted. No new Gaia, asset downloads, model runs or external data queries in this step.

## Core contract and execution boundaries

A possibility space is a declared set of states plus a generator or enumeration rule, coordinate frame, units, epoch/time scale, admissibility predicates, likelihood/prior definitions where applicable, and an explicit search budget. It is not a claim to enumerate physical reality. State IDs are content-addressed canonical serialized envelopes. Separate immutable source receipts and observations, deterministic derivations, posterior estimates, candidate proposals and unknown fields. Synthetic sources must never be marked empirical. A renderer consumes an admitted state snapshot and returns a separate render receipt; never feeds output back as a measurement without explicit provenance and user-supplied evidence.

Pipeline: intake -> validate source/license/frame/units -> normalize evidence -> select solver by capability -> generate or search candidates -> verify hard constraints -> rank if likelihood is defined -> persist state/evidence/solver receipts -> visualize. Contradiction, ambiguous, unique within declared domain, partial search, unknown/unconstrained, timeout and error are distinct. UNSAT requires a sound complete method over the stated domain or a verified certificate; exhaustion or failed model output is not UNSAT. Numerical tolerances, conditioning, floating point and residuals recorded; exact rational/integer arithmetic where applicable. Probabilities conditional on stated model and priors, not calibrated confidence by default. Never renormalize a truncated set as the full posterior; report coverage if known, unknown otherwise.

## Component decisions

| Component | Decision | Evidence and boundary |
|---|---|---|
| Typed Python reference core | Adopt first | Steps 7–8, 16, 18, 23: exact and numerical solver ground truth. Keep small dependency profile; canonical contract not Python-specific. |
| Integer/finite enumeration, algebra | Default when tractable | 24/24 typed math; 4096-seed finite search, 30/30 cases. Distinguish bound from universe. |
| Z3 and CP-SAT | Optional constraint adapters | Step 5 all 92 solutions agreed, Step 8 exact cases; select by domain not one speed ranking. |
| NumPy/SciPy | Adopt in isolated numerical profile | Residuals, graph search and manufactured wave convergence. No general physics guarantee. |
| Bayesian grid | Adopt bounded reference | Step 8 noisy grid; Step 18 exact posterior. GTSAM/PyMC sampling adapters research-only until validated. |
| DuckDB/Arrow/Parquet | Adopt optional catalogue layer | Million-row comparison; no proven global speed superiority. Separate provenance and licensed data layers. Transactional metadata store initially local SQLite, proposed not yet benchmarked; single writer/atomic commits. |
| Astropy, REBOUND | Optional astronomy adapter | Step 5 orbital comparison and frame checks; distribution obligations for REBOUND reviewed before packaging. |
| glTF, trimesh | Adopt portable geometry path | Steps 5/22; explicit Z-up to Y-up conversion and no invented scale. OpenUSD optional authoring, Mitsuba optional forward-render validation. |
| Godot | Primary native interactive renderer | Step 12 native graphical capture; no existing finished GUI. Read-only evidence state. |
| GodRender | Authoritative cinematic service | Step 13 native proof; pinned upstream adapter, no engine fork, FX and browser/backend review pending. |
| NeuralMesh | Model registry and optional authorized dispatch adapter | Step 2 registry stages memory promotion, not proven scheduler. Step 7 distributed computation verified separately. Inspect actual dispatch entrypoint at Step 28; no claim mesh integrated. |
| Lume | Provenance/replay/PRNG patterns | Step 2; adapt typed envelopes, not JSONL as concurrent truth store or model judge as verifier. |
| Alchul / Origo | Optional domain-specific adapters | Alchul fictional research, not empirical evolution; audio worker deferred if weights unpinned. |
| MiniLM | Optional text retrieval | Step 14 one bounded ranking smoke, not semantic verification. |
| SigLIP2, CLIP, ViT | Optional visual proposals | Steps 15/18 synthetic retrieval only; deterministic baseline wins tested gallery. Do not force neural model into every query. |
| Qwen math/coder | Optional parse/explain/propose | Step 16 exact 24/24; coder strict 3/24, math strict 0/24, manually reviewed math 19/24 correct completed. Never authoritative. |
| DDPM guided generation | Experimental visual proposal | Step 17 raw pixel MAE improves, 0/8 exact grammar admissions. Explicit validation before promotion. |
| Procedural world and graph solver | Adopt synthetic domain | Step 23 integer hash/chunks, 12 route comparisons, finite inverse index, analytic wave. No universal physics. |

No compulsory commercial inference API, paid compute or GPU. Local CPU-first; authorized worker backends optional. Use bounded job envelopes (input digest, solver capability/version, resources, deadline, idempotency key), shard disjoint domains, reconcile exact coverage, deduplicate, verify outputs and record actual completed/skipped/failed jobs. Do not equate distributed CPU time with end-to-end latency. Cache only versioned results with validated lineage. External services optional and fail closed without authorization. No automatic asset/model download, no untrusted code execution.

## Domain policy

HYG (CC BY-SA data separate), NASA composite values/nulls; Gaia off. SRTM/Copernicus separate vertical datum; OSM ODbL separate database. PDB experimental deposited models vs PubChem computed conformers; no folding. PBDB age intervals and GBIF occurrences, no absence/phylogeny/abundance inference; final CC0 museum sample and mixed-license fallback fixture-only. COCO annotations only; per-photo rights not cleared. Objaverse per-object terms and attribution, two simple box-like meshes only. ShapeNet gated/no access. Synthetic generator version/seed/finite domain is its evidence, not empirical measurement. Every adapter exposes its own frame, units, epoch, source type, uncertainty and rights metadata. Keep raw/private assets, credentials, weight files and full catalogues out of public Git. Store permitted artifacts separately.

## Release gates

All model redistribution held until exact converted-source provenance, notices and license review; licenses on three converted cards do not clear all ten. Individual data terms, attribution and share-alike preserved; source-terms ledger is not universal permission. Research profiles pinned at observed versions, not wheel hashes; later workflows introduce new packages not included in initial audit. New releases require fresh advisory checks, transitive/native/npm/FFmpeg/browser notices, SHA-pinned Actions, approved hashes, artifact verification, threat model, secrets isolation and project license decision by owner. No claims that old audits imply present security. Research decisions are recommendations selected here for implementation review, not authorization to deploy or redistribute.

## Steps 25–29 acceptance plan

- **25 — State and evidence contract.** Implement versioned schema and validation, typed source/observation/derived/proposal/unknown classes, explicit frame/units/epoch/uncertainty/license/null semantics, canonical hashes, append-only history, migrations and immutable state/render receipts. Offline tests: canonical roundtrip, conflicting evidence retained, invalid unit/frame/digest rejected, missing value not zero, synthetic/empirical separation, no render writes to evidence. No UI or remote intake yet.
- **26 — Exact and probabilistic solver API.** Typed constraints and capability registry, exact bounded enumeration/algebra, numerical residual and probabilistic grid adapters. Replay Step 8/16/18/23 fixtures; unique/ambiguous/contradictory/partial/timeout/error outcomes; all admitted candidates satisfy hard predicates; compare oracle counts, deterministic hashes, tolerances, budget handling, unknown coverage. Neural proposals optional, never verifier. No new model training.
- **27 — Virtual Navigator interface.** Native Godot consuming contract; observation editing, candidate/constraint inspector, provenance/uncertainty display, state history, undo, camera and time controls, domain switching. Initial synthetic world and stellar view. Empty/ambiguous/unique/partial states explicit. Real graphical and interaction tests, state digest unchanged by camera/render changes. GodRender optional export through receipt. Web deployment choice not yet approved.
- **28 — Domain adapters.** Wire already-qualified bounded astronomy (HYG/NASA), Earth/OSM, molecules, biological occurrence/interval, visual constraints, synthetic worlds; reuse prior implementations. Test frame/unit/time transforms, missing fields, license gates, source changes, unavailable service and bounded imports. Optional first-party worker adapter only after actual entrypoint verification; no Gaia or ShapeNet bypass. No global data ingest.
- **29 — Validation and deployment.** End-to-end CPU workflows from evidence -> solver -> persistent state -> actual native display/render; independent replay, security/dependency/licensing/notice checks, failure injection, resource/latency budgets, release packaging and deployment target review. Owner approves deployment/rights decisions. Distinguish technical QC from artistic acceptance. No production-readiness claim until all release gates pass.

Priority is correctness, explicit uncertainty and reproducibility. Performance is measured, not assumed. Research closure means the decisions and boundaries are documented and audited, not that the system has been built.
