# Step 6 — Dependencies and licenses
Status: VERIFIED research audit within active tested Python environments and current registered model families; distribution holds are explicit.

## Evidence
- [Original audit](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47482361234): 8/8 jobs successful, seven isolated Python environments and one model-card job. pip check, install report, dependency metadata with license-file hashes, complete pip freeze and advisory query artifacts. Advisory findings are distinct from job status.
- [Remediation](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47482474635): 4/4 jobs passed and advisory queries returned zero findings and zero skipped dependencies. Replayed baseline integration/exact solver, catalogue, geometry and rendering. Fixed research candidates: Pillow 13.0.0, PyArrow 23.0.1, usd-core 25.11. Historical pins preserved for evidence but blocked from new development profiles.
- 50 unique historical installed package/version pairs including bootstrap; 45 distinct active candidate runtime distribution/version pairs across seven profiles; 103 unique historical package/version/advisory-ID pairs (not distinct CVEs). Four historical environments reported findings. No known findings reported for the seven selected candidate profiles at scan time; not a security guarantee.
- All ten original model cards declare Apache-2.0 (nine) or MIT (one). Exact converted revisions: three declarations; seven absent. Seven explicit upstream links were found; source revision used to create converted bytes remains unproven. All weight bundling held until notice and conversion provenance verification. Model evidence hashes in evidence.json.

## Disposition
Use separate environment profiles, not one combined dependency resolver. `profiles.json` contains exact observed package versions (not artifact hashes) and historical blocked pins. Preserve copyright/NOTICE files when bundling; verify platform-specific native dependencies. REBOUND GPL-3.0-or-later is optional; assess distribution obligations, not assumed escaped by a subprocess. OpenUSD 25.11 is TOST 1.0 plus third-party notices. No project license selected on owner's behalf.

`source-terms.json` records 13 data providers and first-party provenance. Owner has stated project assets are available for reuse; no unnecessary private classification of owner-created work, but individual third-party terms and rights still apply. Existing Drive inventory is not 2,648 independent license approvals. Use exact source license and digest at import; rejected media remains rejected. No data, weights, original files, or credentials copied.

## Remaining release gates
No blanket redistribution approval: exact model conversion sources, every actual imported asset, npm/FFmpeg/browser/system notices, GitHub action SHA pinning, artifact hashes and fresh vulnerability checks at production packaging. Historical Python benchmark workflows retained; use remediated profiles for new work. Future datasets/models must be checked at their designated steps. No new Gaia requests. No extra roadmap phases.
