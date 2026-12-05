# Step 16 — bounded mathematical specialist comparison

Initial [80-token run](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47486088461) retained in baseline-80.json. Follow-up [512-token run](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47486964460), commit `1bd25f44eaed1420f3448540ddaed2ae60e973d4`, all ten jobs successful. [Aggregate artifact](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47486964460/artifacts/15918793180), ZIP SHA-256 from upload log `d117fd722bf755a04e34554ae7435a6477694e2cd92ec71054c2bd25880af813`. Raw logged responses, identities and metrics preserved in results-512.json. Same fixture hash and weights as baseline.

| Method | Strict correct | Truncated | Median ms | Peak RSS MiB |
|---|---:|---:|---:|---:|
| coding | 3/24 | 2 | 998.565 | 1678.69 |
| exact | 24/24 | 0 | 0.679 | 162.49 |
| math | 0/24 | 5 | 37963.990 | 5383.22 |

The strict parser requires FINAL: or a single bare value. Math produced boxed LaTeX rather than the required format. Manual post-hoc review of all 24 Math raw responses: 19 EOS-completed answers mathematically correct, including correct multiple-solution/no-solution content; five truncated (all four least-squares questions and rational-12), no credit for intermediate answers. This is 19/24 (79.17%) completed mathematically correct, not an automated contract pass. Coder strict score remains 3/24; no equivalent manual review claimed. Benchmark uses typed parameters for exact solvers, text for neural models, synthetic cases and nonidentical CPU hosts. Timing descriptive only. No redistribution clearance, no automatic promotion of neural output. Retain typed solvers as authority; optional model proposals need explicit normalization and independent verification. No additional research phase. Step 17 not started.
