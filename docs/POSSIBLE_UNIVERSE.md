# The Possible Universe — game-first integration

The player enters an expedition rather than a solver console. The game is a new facade over the original evidence, solver, catalogue and Godot systems; it does not replace the engine. Mission narrative is fictional and all generated terrain/stars are explicitly synthetic. The notebook exposes exact source, constraints, candidate counts, state IDs and solver receipts.

## Playable systems
- Lost Valley: search the existing 64-seed terrain grammar, collect three deterministic readings, compare admitted candidates, inspect and undo the evidence. Godot renders a 96 x 96 extension of the same generator, preserving original probe coordinates; WASD camera travel, orbit, zoom, surface/overhead views.
- Missing Star: identify a destination in the existing seven-star synthetic space by matching readings. The same solver and timestamps produce identical mission and Godot state IDs.
- Survey route: reuse original Step 23 A* and Dijkstra implementations, require agreement on optimal cost, draw result in the 3D world. Cost is synthetic, not physical travel time.
- Wave chamber: replay the Step 23 verified periodic linear wave integrator through actual Godot mesh frames. Display time/amplitude scaling is illustrative. The original benchmark now uses the same reusable wave_sequence function and retains its analytic convergence check.
- Existing mathematical workbench, data atlas, artifact lab and native Godot inspector remain accessible. External scientific bundles are not silently copied into the deployment. The current real catalogue visualization remains bounded; no global astronomy, geography, molecular or biological game scene is claimed.

## Conversational guide
The official NVIDIA Nemotron 3.5 Bolt E4B Q4_K_M checkpoint is pinned to HF revision f42033d1f1cbbb6c01610ee05d33644e7a611f49 and SHA-256 813360d24b7a366bd376f6ad479d4064d33c00568a9ca69eee514832f31f6514, with llama.cpp b11459 CPU runtime. Official model card: https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB .
GitHub run 48731380408 successfully performed genuine CPU inference: correct remaining count (two), correct synthetic-vs-real distinction, 20.265 s after model load, 6.19 output tokens/s. One bounded test is not general quality validation.
The guide retrieves from original repository documents, includes the server-recomputed mission state, and keeps up to six chat turns. It teaches without changing evidence. This is pretrained-model retrieval augmentation; no custom weight fine-tuning has been performed. Build a verified project-specific supervised dataset and held-out questions before attempting post-training.

Local runtime: set POSSIBLY_GUIDE_URL to the existing compatible server's /v1 base URL (e.g. http://127.0.0.1:8089/v1), optionally POSSIBLY_GUIDE_MODEL=nemotron-bolt. No paid API necessary.
Project development runner: configure POSSIBLY_GUIDE_GITHUB_TOKEN server-side with Actions read/write on this repo, and optionally POSSIBLY_GUIDE_REF (default main). The workflow must exist on main before dispatch. A browser question becomes a bounded workflow request with a unique ID; the UI polls the actual artifact. GitHub Actions is for finite project development/evaluation, not continuous general-purpose hosted chat. Workflow inputs are visible to repo collaborators; never send personal data or secrets. No automatic runner credentials, no new application login. This dispatch path is implemented but not yet live-credential tested. Without either runtime, the game labels its fallback as a field guide, not AI inference.

## Integration ledger
| Capability | Game integration |
|---|---|
| Native solver, evidence and Godot | Direct mission and notebook path |
| Step 23 procedural generator, A*/Dijkstra and wave integrator | Direct expanded terrain, route and wave interactions |
| Scientific catalogue adapters | Existing data atlas, dependent on locally provisioned bundle |
| Artifact analysis | Existing laboratory and actual source-pixel measurements |
| Exact/probabilistic math and range fit | Existing workbench; free-form graphical task editor still needed |
| NVIDIA guide | Verified CPU smoke; configurable live runtime and unverified dispatch path |
| NeuralMesh | Existing hosted/runner and local interfaces inspected; not connected to game execution yet |
| GodRender | Existing verified bounded cinematic bridge inspected; no live player-scene render dispatch yet |
| Image inverse reconstruction / guided diffusion / visual embeddings | Research retained; playable experiments and actual model interfaces not yet connected |
| Orbital mechanics / molecular / biological / geographic worlds | Research retained; domain-specific rendering and live data provisioning still needed |
| Gaia | Prior bounded research separate; do not imply full Gaia sky integration |
| Production deployment | Not changed; this branch must pass actual gameplay smoke before merge |

GitHub CI uses the same Godot WebAssembly engine and Python backend, and tests the original GUI plus expedition, route, wave, undo and guide behavior. Do not claim all capabilities connected or deployment accepted before results. No additional access restrictions introduced.

## Observatory integration (game/stack-integration)
The additional observatory station is part of the same browser application. Orbital dynamics use the Step 5 normalized gravitational equation with SciPy DOP853 and checked energy, angular momentum and one-period closure. The image detective uses the original 36-state Step 17/18 fixtures and exact admissibility, conditional Gaussian weights, contradiction and evidence-reveal interactions. Atlas geometry uses the original digest-verified catalogue layers, normalized Cartesian points, separate longitude/latitude/elevation scaling, geological age intervals and record metadata. No missing empirical coordinates or bonds invented. The full historical data layer restoration remains an explicit local process; real layer tests use the existing retrieval pipeline and do not publish raw datasets. 

The research station can submit six pre-existing GitHub workflows (GodRender synthetic cinematic replay, constrained diffusion, neural navigation, visual embeddings, catalogue restoration and procedural world benchmarks) and follow actual run metadata and artifacts. It does not yet render the player's arbitrary scene through GodRender or perform arbitrary real-image neural reconstruction. It uses the same configured repository-scoped POSSIBLY_GUIDE_GITHUB_TOKEN and the main branch. Without a token, the interface opens the original workflow page. 

NeuralMesh companion mode uses its existing hosted /api/mesh dispatch/poll protocol. Set POSSIBLY_MESH_URL to the exact owner-authorized endpoint and POSSIBLY_MESH_TOKEN to the existing server access token, privately in host settings. It sends bounded current mission context and explicitly disables experience journaling. No new login, no copy of NeuralMesh model weights or memory, no change to NeuralMesh access policy. Mocked API contract and absence-of-config behavior are tested; live credentials and real cross-repository execution must be verified separately. NVIDIA remains the default companion.

For local use, download the possible-universe-game artifact from a successful Godot WebAssembly integration run and extract it. Install requirements using Python 3.12 and run python -m tools.serve_game, then open http://127.0.0.1:4173. The package contains the compiled WASM, browser interface, original Python engine and relevant research code. No Godot editor or Node installation is required for playback. External models and catalogue bundles are separate; no credentials are bundled. The original data restoration procedure remains in DOMAIN_ADAPTERS.md; the launcher will use out/catalogues by default.
