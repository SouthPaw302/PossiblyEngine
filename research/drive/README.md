# Step 4 — Drive research and asset inventory
Status: **PARTIAL — priority collections verified; full recursive inventory and permission audit not complete.**
## Findings
47 explicitly inspected folders contained 282 direct file entries totaling 4,323,722,553 reported bytes. Counts are not unique content or a full account inventory; compressed packages may contain overlapping copies. See inventory-summary.json for aggregate results. Detailed private folder paths and source references were retained in the user-facing inventory only, not published here.
- Geometry: six original source environment packages with standalone GLB files and provenance/asset manifests; 40 texture PNGs across two material collections; Godot import-ready and web-preview packages. One representative mesh SHA-256 from Drive metadata agrees with prior repository provenance.
- Cinematic: source clips, FX proof receipts, review renders, delivery bundles, authoritative production knowledge. Keep acceptance status and source lineage; do not import rejected or unreviewed assets as approved.
- Scientific: source and derived scientific packages (HDF5, tabular, archives, model checkpoints, visual proofs); private adapter only. No scientific data or source identifiers copied.
- Persistent memory: two SQLite backup/active file entries found via the media-aware mount despite legacy search reporting none. Metadata only; no personal memory imported or opened.
- Audio: seven ONNX staging files (input/analysis packages and audio), not seven models.
## Access audit
Eight sampled direct metadata queries returned owner-only access. This covers four project roots and four representative files, not all descendants. Every asset defaults to private and not approved for public distribution. File ownership and technical access are not copyright/license approval.
## Method and limitation
Drive search enumerated broad folder structures but omitted actual binary files. Mounted Drive listings exposed binaries, including the previously invisible SQLite files, but explicitly do not support recursive listing. Direct media-aware folder listing was used for the priority groups and no next cursor was returned for those selected listings. The remaining deeper branches are not claimed complete. A full private file-level manifest with per-file metadata and permission decisions is still required for the original Step 4 exit criterion.
## Next actions within Step 4
Finish the remaining branches using direct paginated folder traversal; preserve file IDs, exact path, MIME type, reported size, modified date and provider checksum where returned in a private manifest. Validate permissions before importing each candidate. Deduplicate by checksum only, never by title. Keep public summary separate from private locators and raw media. Step 6 owns licensing clearance. No Drive sharing, uploads, moves, or deletions performed.
