# PossiblyEngine — Virtual Navigator
Constraint-driven navigation of mathematical possibility spaces. Research Steps 1–24 closed: 23 verified within bounded scopes and Gaia (9) deferred by owner. Step 24 consolidation audit passed in run 48248361364. The architecture is a selected implementation design, not a finished navigator.

- [Numbered roadmap](research/ROADMAP.md)
- [Architecture decision and acceptance gates](research/consolidation/ARCHITECTURE.md)
- [Frozen evidence index](research/consolidation/index.json)
- [Research consolidation audit](research/consolidation/EVIDENCE.md)
- [Dependency and source terms](research/licenses/README.md)
- [Agent handoff](HANDOFF.md)
- [State and evidence contract](docs/STATE_EVIDENCE.md) (Step 25 verified)
- [Solver API](docs/SOLVER_API.md) (Step 26 verified)
- [Native Virtual Navigator](docs/NAVIGATOR.md) (Step 27 verified)
- [Scientific domain adapters](docs/DOMAIN_ADAPTERS.md) (Step 28 verified; Gaia extension submitted)
- [Local release candidate](docs/RELEASE_CANDIDATE.md) (Step 29 submitted)

Reproduce individual experiments using their pinned workflow profiles, not a single combined environment. Owner reopened bounded Gaia intake Dec 9; no bulk intake. No private assets, bundled model weights or third-party source code copied here. No project license selected. Steps 25–29 require explicit direction after research review.

## Experimental scientific domain — Computational Artifact Analysis

On the isolated `research/tilma-observatory` branch, the [artifact analysis workspace](research/artifact-analysis/README.md) introduces local image measurement and a native Navigator workspace. First case: [Tilma Observatory](research/artifact-analysis/tilma-observatory/README.md). Implementation submitted; native runtime verification pending. No change to existing solver or release claims.

## Standalone explorer

[Godot application and local Gaia provisioning](docs/EXPLORER.md). The web root opens the independent browser possibility explorer; full-screen Godot is at `/godot/index.html`, the original workbench at `/?view=navigator`, and other views use `/?view=…`.

## Current application development roadmap
[Master roadmap](docs/MASTER_ROADMAP.md) and [persistent scientific store (Step 13)](docs/SCIENTIFIC_STORE.md).
