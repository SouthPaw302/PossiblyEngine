# Step 4 — Drive research and asset inventory
Status: **VERIFIED — recursive inventory of identified relevant project archives and access classification complete.**

The previous 47-folder priority survey is superseded by a breadth-first traversal of relevant project roots. All 466 folder pages were consumed; no folder or metadata queue remains. There are 2,648 distinct file IDs totaling 31,466,724,816 reported bytes. The machine-readable public-safe aggregate is [inventory-summary.json](inventory-summary.json). A detailed user-facing asset index retains all file identities, folder paths, source links, sizes, modification times, and access observations.

| Collection | Folders | Files | Reported GB |
|---|---:|---:|---:|
| Additional AIVideoEdit archive | 1 | 0 | 0.000 |
| GodRender | 63 | 374 | 4.806 |
| AIVideoEdit | 290 | 1561 | 21.466 |
| Alchul | 66 | 444 | 0.819 |
| Libertas0 | 8 | 11 | 0.231 |
| Atlas archive | 23 | 142 | 3.206 |
| Alchul transfer | 2 | 29 | 0.181 |
| Atlas research | 8 | 64 | 0.537 |
| ONNX staging | 1 | 7 | 0.051 |
| World concepts | 1 | 1 | 0.003 |
| Engine atlas | 1 | 9 | 0.002 |
| NeuralMesh | 1 | 2 | 0.003 |
| Alchul desktop | 1 | 4 | 0.159 |

## Verification
- 2,648/2,648 records have an ID, reported size and modification time. 2,535 reported not shared; 112 have an anyone-access grant; one has restricted sharing. No unresolved access classifications. The 113 initially unresolved sharing records were directly checked, along with two equal-size controls: 115 direct metadata records, 114 provider SHA-256 and MD5 records.
- 19 matching SHA-256 groups contain 39 distinct file entries, including 20 redundant copies beyond one per group. These are provider metadata matches, not a fresh byte-by-byte audit. 191 equal-size groups (507 files) are candidates only; same size alone is not proof. No files deleted.
- Verified rollups: folder, file, byte, access and MIME totals reconcile; one live file changed size during the scan. Counts are listing-time metadata, not an atomic snapshot.
- Reusable assets include 24 GLB geometry files, 825 PNGs, 332 JPEGs, 565 MP4 videos, 225 JSON files, 34 Python scripts, 12 HDF5 files and 281 application/zip packages. Use source provenance, acceptance status and model/data terms; do not treat rejected renders as approved.
- Prior representative geometry checksum/provenance match remains recorded in Git history. Existing production and research registries remain authoritative. NeuralMesh memory database metadata only; no contents opened.

## Scope and remaining gates
This is a complete traversal of the selected project folder trees, not a scan of unrelated personal folders or archive internals. Provider checksums were only collected during targeted direct metadata checks; full asset-byte verification, content deduplication, and license review remain import-time requirements or Step 6. Technical access is not a license grant. No source files were moved, deleted, copied or shared. No original data or exact Drive locators are committed into this public repository.
