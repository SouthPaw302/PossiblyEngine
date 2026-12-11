# Computational Artifact Analysis

A scientific domain of PossiblyEngine, independent of existing terrain and catalogue solver state. First case: Tilma Observatory (Our Lady of Guadalupe). No predetermined religious, historical, or physical conclusion.

## Current implementation
- Native Navigator workspace: local photo import, original/negative/grayscale/contrast/gradient layers, scroll and 0.1–4× display zoom, click two source-pixel points for distance and angle.
- Python engine: input SHA-256, EXIF-oriented coordinate frame, luminance entropy, gradient coherence, fixed-midline mirror correlation, bounded 2D FFT peak, lossless PNG derivative layers and local JSON receipt.
- No image synthesis, network fetch, or automatic promotion into the evidence database.
- Source files remain local; no rights assumptions or redistribution.

## Run
From root with Python 3.12, Godot 4.4.1:
```sh
python -m pip install numpy==1.26.4 Pillow==12.0.0
godot --path navigator
# or
python tools/artifact_bridge.py --source /path/to/photo.jpg --output out/artifact-analysis
```
Choose Computational Artifact Analysis in the top workspace selector. All coordinates are EXIF-oriented source pixels; zoom adds no samples. Full-frame metrics are descriptive and may include frame, reflections, wear, and compression.

## Roadmap
1. Acquire original optical-resolution files, archival front/reverse and calibrated conservation images; verify provenance and rights.
2. Region masks, projective rectification, textile frame and uncertainty.
3. Feature graph, point-process analysis, geometric relationships, wavelets and topology.
4. Material/optical models with calibrated data; test competing image-formation hypotheses.
5. Prespecified null distributions, held-out controls, multiple-testing correction and reproducible receipts.
6. Integrate validated observation contracts and bounded solvers; reuse external engines only after interface and license verification.
7. Publish a local interactive evidence atlas. No public deployment or material claim yet.
