# Step 21 — bounded biological dataset intake evidence

[Run 47502849207](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47502849207), all four jobs passed, experiment commit `c1ee3f791983cea2efc1e3bc492737d3a9fef70c`. [Comparison artifact](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47502849207/artifacts/15924998841), ZIP SHA-256 `4f33005b73fc7d9a6e4574417cb4d0e04063c93efc78ada0fae1744bea6ca375` from upload log. Full logged aggregate, source receipt metadata, citations and artifact IDs in results.json. Time-limited runner artifacts contain coarse normalized records, not raw payloads.

| Source | Returned/admitted | Verification |
|---|---:|---|
| PBDB Trilobita | 100/100 | 300 interval tests; CC0 |
| PBDB Cetacea | 100/100 | 300 interval tests; CC0 |
| GBIF Field Museum bird collection | 14/14 | 13 mallard and 1 common raven, CC0 |
| Total | 214/214 | 600 fossil interval checks, 9 license and 12 scope guards |

GBIF scope: US, 2020–2022, 4 coarse geographic cells; coordinate uncertainty reported for 12 records and unknown for 2. Dataset attribution: Grant S, Webbink K, Marks B (2024), Field Museum of Natural History (Zoology) Bird Collection, version 14.22, https://doi.org/10.15468/exkxdx, accessed via GBIF on 2026-12-05. Dataset DOI is not a DOI assigned to this search.

Prior failures retained in diagnostic JSON and README: overly strict dataset/occurrence license equality; combined scope rejection; 74 records specifically rejected by deprecated PRESENT vocabulary. GBIF official API enum source maps PRESENT to DETECTED and ABSENT to NOT_DETECTED, so canonical DETECTED now queried and raw status retained; missing and unknown values remain excluded. Museum-first sample with matching dataset/record CC0 passed; mixed-license fallback guarded by fixtures but not exercised in final live admitted data. No blanket licensing clearance, no multimedia licensing claim. Fossil records are age intervals, not exact species lifespan; coarse modern-coordinate cells are not paleogeographic locations; occurrence counts do not establish abundance, absence, phylogeny or evolutionary trajectories. No global intake. Step 22 not initiated.
