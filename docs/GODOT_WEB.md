# Godot WebAssembly integration
The original Godot 4.4.1 Navigator uses Compatibility rendering, single-thread Web export and same-origin HTTPRequest calls on Web. Native OS.execute paths remain for desktop. On Web the actual Python service owns solving, evidence replay and image measurements. The Godot canvas builds the original meshes and cameras, not a video or JS projected substitute.

## Build and run
From repository root: start the Python engine using the instructions in VERCEL_DEPLOYMENT.md. In services/web run npm install and npm run build:full, then npm run preview. build-godot.sh retrieves versioned official Linux editor and export templates, exports navigator/ to public/godot/, verifies HTML/JS/WASM/PCK, and Vite copies these into dist. The template archive is large; cache the extracted web template and editor. No binaries are committed. Generated files are not source. The Vercel Services buildCommand runs the same build. Ensure build input includes the repository's navigator/ directory (outside the frontend service root). Actual provider packaging and download limits must be checked.

The unified UI has a Godot 3D Navigator tab and a direct /godot/index.html link. The original browser workbench remains available for mobile fallback and advanced mathematical solver access. The same-tab synthetic observation log is shared via sessionStorage and reloaded when switching renderers; do not use both independent windows as concurrent editors. Godot Web supports terrain/stellar, candidate previews, bounded search, exact/Gaussian observations, undo, catalogue selection when bundles exist, and artifact sample or file analysis through the existing API. Browser image layers are thumbnails; pixel-coordinate selections are approximate. The native version remains the high-resolution option. No authentication gate added.

## Verification
Godot WebAssembly integration workflow exports and runs the built frontend with the original Python API, Chromium software WebGL, and browser automation that drives the existing Godot controls. The smoke script checks actual geometry nodes, receipt IDs, state identity under candidate changes, partial/full search, unique and contradictory constraints, undo, artifact layer texture and known wavelength, and the browser math workbench. This is not proof of manual usability or public-host deployment. The same workflow supports a manual base_url input for a deployed HTTPS origin. No production URL is assumed. Access settings are owner-managed. No data bundles or distributed workers were added by this change.

## Standalone scientific startup and local provisioning
The root launches the full-screen Godot explorer. When catalogue data is available it selects Gaia DR3, then DR4, then HYG; otherwise it labels the original synthetic star expedition. The advanced browser workbench remains at /?legacy=1. Catalogue sources, selected rows and limitations appear in the scientific notebook. The rendered points are normalized, not a physical flight simulation or a complete Gaia census.

Run from the repository root (or unpacked game package) after installing requirements. To restore the 19 previously verified research layers locally, use an authorized GitHub token with Actions artifact read access in the environment. The pinned artifacts must still exist and match their recorded digests:

```sh
python -m tools.fetch_adapter_artifacts out/adapter-input
python research/datasets/exoplanet_intake.py
python -m tools.build_catalogues out/adapter-input out/catalogues out/exoplanets/state.json
```

For Gaia noncommercial research, explicitly acknowledge the source terms and choose a release. DR4 is independent and may be unavailable; DR3 does not substitute for DR4 measurements:

```sh
python -m tools.provision_gaia --release DR3 --acknowledge-noncommercial-research
python -m tools.serve_game
````

Open http://127.0.0.1:4173. Use a fresh output directory to replace existing catalogue layers; a different Gaia release can be added separately. These commands do not grant publication permission. Keep restricted layers on loopback; no catalogue rows or Gaia screenshots are uploaded by these browser tests. Public hosting remains a separate clearance and deployment step.

## Explorer camera, cinematic replay and catalogue companion
Standalone and embedded modes now use explicit URL routing. The Godot explorer has record navigation, object focus, camera turns and a smooth four-second camera arc using the Step 13 verified viewing arc. Normalization is fixed to the entire bounded layer, so selecting a different object does not rescale space. Camera motion is presentation-only. The GodRender replay button dispatches the existing pinned Step 13 synthetic research workflow when credentials are configured, then checks status and opens the actual run. This is not a render of the selected catalogue and does not promote FX or production media.

The catalogue companion reads the exact digest-validated selected row on the Python server, returns its values with units, source and limitations, and retrieves original research excerpts. By default it is a deterministic field guide, not an LLM. To explicitly enable a local model for catalogue questions set POSSIBLY_CATALOGUE_LOCAL_MODEL=1 and a loopback POSSIBLY_GUIDE_URL; remote endpoints and GitHub dispatch are excluded from catalogue chat. Mission chat retains its existing NVIDIA and NeuralMesh options. No new model training is claimed. The existing solver and research layers remain unchanged.

## Selected-environment cinematic rendering
The Render this environment button uses the exact selected catalogue row and normalized point set, not the fixed synthetic replay. This path is explicitly local-only. Install Godot 4.4.1, FFmpeg/ffprobe, the Python requirements plus opencv-python-headless==4.11.0.86, and a clean GodRender checkout pinned to `03e4d790a2cfb14b4e9848ee5f5f948f9498a4eb`. Run from a graphical desktop (Linux CI uses Xvfb). Set POSSIBLY_LOCAL_CINEMA=1, POSSIBLY_GODOT to the Godot executable, POSSIBLY_GODRENDER_DIR to the checkout, and launch python -m tools.serve_game on loopback. Render, check status, then play the verified MP4. The local output folder defaults to out/local-cinema; no upload or publication. One job at a time, up to 16 per server session. A selected record without spatial coordinates cannot be rendered. The CLI tools.render_atlas provides the same path for research verification. The four-second, 96-frame 640x360 camera orbit is a normalized view, with marker sizes/colors, a decorative orientation grid, and an original synthesized artistic score; no physical sound or measured luminosity is asserted. GodRender's native shot and assembly receipt are checked against source hashes and independent decoded frames. No unapproved FX are requested. The existing fixed synthetic replay remains a separate button.

## Domain presentation and empirical guide qualification
The shared atlas presentation script is used by both Godot Web and offline native cinema. Stellar layers are fog-free and use only symbolic markers (where magnitude is available, marker size encodes relative magnitude; it is not a star diameter). Terrestrial point clouds have illustrative haze and warm lighting, not measured weather. Molecular symbols use an element palette and directional lighting; no bonds or physical radii are inferred. The local soundscape button is opt-in and uses the same original procedural score family as GodRender: stellar drone, synthetic wind, laboratory pulses and a neutral laboratory ambience. These are not observed sounds or physical simulations. Web Compatibility is the supported renderer; advanced volumetric FX are not claimed.
The pinned Nemotron CPU runner now executes a three-question empirical DR3 benchmark using two selected records, including a follow-up and context switch. The guide validates the generated exact record ID and requested source values before exposing the model explanation. Unverified model output falls back to the field guide. Only aggregate checks and timing are uploaded, no raw model prompts or catalogue values. The model explanation itself is not independently verified as scientific evidence, and no fine-tuning or distributed inference is claimed.
