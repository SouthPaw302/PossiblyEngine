# Step 18 — verified navigation comparison

[Run 47488654050](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47488654050), four jobs passed; [comparison artifact](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47488654050/artifacts/15920060228), SHA-256 756056bca4f793267e3ca2c3bbdfe539102084055e87f8fa42754497f49796fe from log. Full logged results and identity records in results.json.

| Route | Truth top-1 (18 satisfiable) | Certified contradictions | Median ms |
|---|---:|---:|---:|
| Isolated exact | 12 | 6/6 | 0.422 |
| CLIP | 2 | 0 | 10.827 |
| SigLIP2 | 3 | 0 | 39.609 |
| Hybrid CLIP | 10 | 6/6 | 11.128 |
| Hybrid SigLIP2 | 11 | 6/6 | 39.894 |

Both hybrids had zero false admissions, but mean posterior mass covered was 65.24% and 73.67%; minima 1.22e-30 and 2.44e-30. Partial singleton not a uniqueness certificate. Exact posterior is conditional on specified prior and noise; its truth score can be imperfect even when mathematically exact. Six repeated trajectories, 36 states, structured evidence for solver vs raster for model. Do not generalize timings or ranking to huge spaces. Exact enumeration preferred in this scope; proposals useful only with independent verification and honest partial status. Peak RSS exact 45656 KiB, CLIP 287084 KiB, SigLIP2 306884 KiB. All artifacts time-limited. No model distribution clearance.
