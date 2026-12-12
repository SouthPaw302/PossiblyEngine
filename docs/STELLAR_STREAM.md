# Fixed-frame stellar streaming
Experimental extension of the verified 23-layer baseline. DR3 and DR4 remain separate. The HEALPix base partition is derived using the documented source_id / 2**59 integer interval (Gaia DR3 and DR4 archive data model). Each tile is bounded to 2048 high-SNR records with estimated distance <200 pc; sorted prefixes are NOT representative or exhaustive. The first live qualification uses eight partitions per release (max 32,768 rows across both releases). No all-sky or million-record claim.

Local noncommercial setup in an existing locally restored catalogue bundle:
```sh
python -m tools.provision_gaia_tiles --release DR3 --tiles 0 1 3 4 6 7 9 10 --acknowledge-noncommercial-research
POSSIBLY_GAIA_STREAM=1 python -m tools.serve_game
```
Select a Gaia sky tile. WASD moves through the fixed display frame; the renderer queries local indexed neighborhoods as focus changes. Inspect nearest star opens its actual tile and source record for the existing guide and cinema. Each tile retains provenance, raw retrieval files and local manifest. CI retains only receipts, not data. Do not expose the research bundle to the public. Stream cache is bounded and is invalidated on manifest/file stamp changes; no provider calls per frame. Render marker sizes are visual symbols. New browser interaction and live ingestion qualification pending.

Current limits: eight base partitions for first qualification; no finer nested paging, completeness, epoch propagation, Roman crossmatch, or persistent hosted copy. Existing research domains are preserved.
The initial 4096-row live tile failed the 2 MB canonical record limit. This revision preserves the original safety contract, caps each tile at 2048 rows, and uses eight tiles per release. An actual Chromium/Godot flight test checks nearest-object record selection, guide grounding, and changed spatial center after movement. Results pending.

Step 01: bounded TAP/UWS async-first ESA queries, sync fallback, cleanup, validated raw replay, per-tile recovery and explicit partial receipts. No archive bypass; sequential requests per release. Local raw files are retained for restart; runners still upload only receipts. Full coverage fails qualification until all requested partitions succeed.

Step 01 correction: live DR3/DR4 tile 03,07,09,10 repeatedly aborted while 00,01,04,06 succeeded; actual Godot flight passed on 8192 DR3 records. Split problematic base pixels into four disjoint nested children (512 records each), removing server-side ordering only for child queries and sorting merged original CSV records locally. Child raw bytes and receipts are independently checked and retained for resume; aggregate replay verifies every child. All eight requested base pixels and exactly 2048 rows per pixel remain mandatory. No synthetic filler, raw data upload or reduced pass threshold.
