# Expanded astronomical ingestion — Gaia and Roman

December 11, 2026. Independent experimental intake; existing verified baseline unchanged.

- DR3 and DR4: bounded high-SNR nearby sample, up to 1,024 records per release, archive fallback ESA / AIP / ARI, photometry and proper-motion fields, derived inverse-parallax Cartesian positions and linearized errors. A capped response is not a complete 50 pc census. Do not equate source IDs across releases. 
- Roman: live public commissioning WFI program 1006, exposure footprint centers, filter, detector, timestamp, product inventory, no invented distance. This stage queries real observation metadata, not image pixels or individual stellar detections. Separate later stages: calibrated ASDF / Parquet source catalogue cutouts, WCS validation, epoch-aware Gaia crossmatch with uncertainty, and Godot sky overlay.
- Each output is a separately hashed native catalogue layer. Raw archive data stay local; CI uploads compact receipts only. The existing per-layer cap and rendering sampling are not changed.
- No synthetic fallback. Failed archives remain explicit. No blanket public redistribution permission.

Local run from repository root in a fresh output directory:
```sh
python -m pip install -r requirements.txt
python -m tools.astronomy_intake DR3 --acknowledge-noncommercial-research
python -m tools.astronomy_intake DR4 --acknowledge-noncommercial-research
python -m pip install astroquery==0.4.12
python -m tools.astronomy_intake Roman
POSSIBLY_CATALOGUE_DIR="$PWD/out/astronomy/catalogues" python -m tools.serve_game
```
Gaia terms: https://www.cosmos.esa.int/web/gaia/credit-and-acknowledgement
Roman archive: https://archive.stsci.edu/missions-and-data/roman
Roman access: https://outerspace.stsci.edu/spaces/Roman/pages/473858402/APIs
Roman example: https://spacetelescope.github.io/roman_notebooks/notebooks/data_discovery_and_access/data_discovery_and_access.html
Status: submitted, live workflow and frontend qualification pending.
