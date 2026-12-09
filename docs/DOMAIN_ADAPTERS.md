# Step 28 — bounded scientific domain adapters

Existing research data are reused rather than redownloaded: thirteen exact historical GitHub artifact ZIPs are pinned by run, artifact ID and SHA-256 in adapters/artifacts.json. Authorized read-only Actions token required for retrieval; redirect carries no token, ZIP paths/size/hash checked. NASA exoplanet output was not retained in the earlier artifact inventory, so the original capped intake script is rerun. No Gaia or ShapeNet requests. Expired/missing/changed artifacts fail closed, not silently replaced.

The local canonical catalogue bundle has independent per-layer digests and source metadata. All values normalized to decimal strings or explicit null. Catalogues retain source frame/units/rights and limitations; raw assets not committed, no global data mirror. Import selection creates immutable v1 source/frame/space/evidence/state records. Deposited models and provider-derived values are classified as derived with unknown uncertainty; computed conformers as proposals; null fields unknown. The selected row is a reference, not a certified physical state. Filters support typed exact comparisons and explicit units, three-valued unknown propagation. Definite matched indices replay through the exact finite solver; the proof concerns those declared indices only, not physical-world absence or validity. Filter query and selected record are separate snapshots and receipts; no probabilities assigned to catalogue entries.

19 layers: HYG, NASA composite host data, SRTM and Copernicus separate datums, OSM summary (no archived road graph), PDB three deposited structures (large one split into two layers), three PubChem conformers, two PBDB fossil groups, GBIF CC0 museum occurrences, COCO annotation metrics (no photos), two separately licensed Objaverse reference mesh summaries/silhouette validation (no raw GLB), 12 procedural terrain archive cases. No automatic unit/datum conversion or time propagation; no missing value filled. No biological evolution, folding, general reconstruction, or road routing claim. Native catalogue selection shows bounded point previews for Cartesian coordinates only, normalized for display, and metadata for other layers. UI supports exact single-column filter and clear, no observation promotion or solver probability on catalogues. CLI supports one typed filter; Python API supports conjunctions. Existing synthetic navigator remains available. First-party NeuralMesh dispatch/GodRender export are not integrated by this step; actual worker service entrypoint remains unverified and optional.

Local run from repository root with Python 3.12, NumPy 1.26.4 and Godot 4.4.1:
```sh
# Use an authorized read-only token in the environment; never commit it.
python -m tools.fetch_adapter_artifacts out/adapter-input
python research/datasets/exoplanet_intake.py
python -m tools.build_catalogues out/adapter-input out/catalogues out/exoplanets/state.json
python -m tools.verify_adapters out/catalogues out/adapter-evidence
POSSIBLY_CATALOGUE_DIR="$PWD/out/catalogues" godot --path navigator
```
On Windows set the corresponding environment variable. Archived data retention is time limited; if artifacts expire, separately authorized re-intake and digest requalification required. Local bundle is trusted input; manifest hash checks are not a signature or OS sandbox. Source-specific terms remain research-only (including HYG attribution/share-alike, separate ODbL, provider product terms, per-object rights); no bulk redistribution clearance. CI publishes compact receipts rather than raw data or licensed catalogue bundles. Step 29 release checks remain.

Status: VERIFIED run 48258302772, 19 layers and 11451 rows, 247-record audit, five native captures. See docs/evidence/step-28.md. Gaia separately reopened by owner Dec 9; noncommercial research-only layer, not part of the 19-layer baseline.
