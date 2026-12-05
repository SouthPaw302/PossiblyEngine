# Step 5 — External engines and scientific literature
Status: experiments dispatched; results must be checked before closure.
## Candidate selection
| Role | Candidate | Decision boundary |
|---|---|---|
| Exact logical search | Z3 | Verified Step 8, compare enumeration here |
| Discrete optimization | OR-Tools CP-SAT | Integer constraints; not general nonlinear real arithmetic |
| Continuous optimization | SciPy | Existing baseline; compare integrator here |
| Probabilistic factor graphs | GTSAM / PyMC | Candidate; avoid implying universal inference |
| Catalogue query | DuckDB + Parquet / Arrow | Compare against NumPy filter; not a replacement for dense tensor storage |
| Dense and chunked data | HDF5 / Zarr | Candidate for later domain adapters |
| Coordinates | Astropy | Explicit units/frame; no new Gaia retrieval |
| Gravity | REBOUND | Compare IAS15 and WHFast to analytic circular orbit and SciPy |
| Composable scene representation | OpenUSD | Candidate authoring/interchange, not truth database |
| Portable mesh | glTF / trimesh | Geometry transfer, not full USD composition semantics |
| Forward and inverse rendering | Mitsuba 3 | CPU forward-render likelihood ranking; gradient inference untested |
| Interactive rendering | Godot | Already verified Step 12; keep native renderer |
| Cinematic rendering | GodRender | Step 13; no duplicate engine |
| Astronomical visualization | OpenSpace / Celestia / Gaia Sky | Research-only; Gaia deferred by owner |
| Neural perception and generation | CLIP/SigLIP, ControlNet, DPS, V-JEPA | Steps 15–18, not exact solvers |
## Primary research references
- Karth & Smith (2017), WaveFunctionCollapse is Constraint Solving in the Wild: https://isaackarth.com/papers/wfc_is_constraint_solving_in_the_wild/ — local compatibility constraints; no global physical validity guarantee.
- Mansinghka et al. (2013), Approximate Bayesian Image Interpretation using Generative Probabilistic Graphics Programs: https://arxiv.org/abs/1307.0060 — stochastic generator, renderer, likelihood, inference.
- Kulkarni et al. (2014), Inverse Graphics with Probabilistic CAD Models: https://arxiv.org/abs/1407.1339 — explicit shape priors and posterior sampling.
- 3DP3 (2021 preprint), 3D Scene Perception via Probabilistic Programming: https://arxiv.org/abs/2111.00312 — structured scene inference from RGB-D with proposals.
- Chung et al. (ICLR 2023), Diffusion Posterior Sampling for General Noisy Inverse Problems: https://arxiv.org/abs/2209.14687 — learned priors constrained by measurements; approximate posterior, no hard-constraint guarantee.
- OR-Tools CP-SAT: https://developers.google.com/optimization/cp/cp_solver — bounded discrete constraints.
- DuckDB Parquet: https://duckdb.org/docs/stable/data/parquet/overview — projection/filter pushdown.
- REBOUND integrators: https://rebound.hanno-rein.de/ipython_examples/WHFast/ and https://emac.gsfc.nasa.gov/?cid=2207-127 — gravitational integrations; domain-specific.
- OpenUSD specification: https://aousd.org/usd-core-specification/ — composition, references, variants.
- Mitsuba 3: https://mitsuba.readthedocs.io/en/stable/src/key_topics/variants.html — scalar/LLVM/CUDA modes; differentiability not established by forward smoke.
## Research decisions
Use an engine-independent state and evidence contract, separate representations from observations. A candidate is admitted only with source/version, domain and units, solver/render provenance and an appropriate validation test. Use standard interchange, not whole-project forks. Benchmark versions are deliberately fixed test baselines, not latest or production security recommendations; Step 6 reviews dependency terms and locks. Tests are synthetic, CPU-only, no private files or remote scientific catalogue retrieval.
