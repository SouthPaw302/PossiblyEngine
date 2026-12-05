# Step 5 — External engines and scientific literature
Status: VERIFIED bounded CPU comparisons; all five corrected-run jobs passed.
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

## Additional primary references
- Dellaert and Kaess (2017), Factor Graphs for Robot Perception: https://www.cs.cmu.edu/~kaess/pub/Dellaert17fnt.html — exploit sparse local measurement factors; GTSAM runtime remains a candidate.
- Khronos glTF 2.0: https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html — right-handed Y-up geometry, not arbitrary world coordinates.
- Zhang et al. (2023), ControlNet: https://openaccess.thecvf.com/content/ICCV2023/html/Zhang_Adding_Conditional_Control_to_Text-to-Image_Diffusion_Models_ICCV_2023_paper.html — spatial conditioning, not exact constraint proof.
- V-JEPA 2 (2025): https://arxiv.org/abs/2506.09985 — learned predictive state and planning, not physical simulator or evidence guarantee.
- OpenSpace official documentation: https://docs.openspaceproject.com/latest/ — multiscale astronomical visualizer, not selected as core.
- Zarr: https://zarr.readthedocs.io/en/v2.13.6/ — chunked compressed multidimensional storage.

First run 47481902862 passed 4/5 cases; rendering failed at the Mitsuba 3.6.4 camera API (look_at requires a transform instance and typed points). Corrected the call and strengthened the glTF fixture to test a non-symmetric Z-up to Y-up conversion. No failure is suppressed.

## Verified results
Run: https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47482004023 — five successful jobs, source commit e161e2aaf3ee87b9b8fa192d095a210b1a3804a3. See results.json for machine-readable log values.
- Exact search: CP-SAT 21.68 ms, brute permutations 22.43 ms, Z3 548.41 ms; all 92 solutions identical, infeasible CP-SAT case detected. Not a general solver ranking.
- Catalogue: 1,000,000 rows, 2,243 matches, NumPy and DuckDB identical; 3,078,680-byte Parquet. Warm DuckDB median 8.18 ms vs in-memory NumPy 7.84 ms. Selective disk query is useful, not demonstrated faster for this fixture.
- Physics: 100 circular test-particle periods; WHFast 2.63 ms, IAS15 16.59 ms, SciPy DOP853 479.81 ms. Position errors 3.10e-11, 1.60e-12, 1.24e-8 respectively; normalized coordinates. Astropy frame/unit checks passed. Not a multi-body stability or observational validation.
- Geometry: two USD variants replayed; asymmetric box Z-up to Y-up conversion and GLB roundtrip preserved bounds, 12 triangles, volume 24. Separate fixtures, not general USD-to-glTF exporter.
- Rendering: Mitsuba scalar_rgb 64x64, 8 spp; four known candidates ranked by MSE, correct position 0.5 selected, identical seeded target error 0. No gradient-based inference or noisy-data accuracy claimed.
## Disposition
Adopt optional CP-SAT for discrete constraints, DuckDB/Parquet for catalogues, Astropy for units/frame transforms, REBOUND for gravitational adapters, and glTF for portable geometry. OpenUSD and Mitsuba are qualified research candidates with bounded proofs; keep optional. GTSAM, PyMC, Zarr, OpenSpace, Celestia and neural methods remain literature candidates, not runtime-qualified here. No Gaia work restarted. Step 6 handles distribution and security review; steps 13 and 15–18 retain their original integration/model scope.
