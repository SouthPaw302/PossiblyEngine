# Step 17 — bounded constraint-guided generation evidence

[Run 47488072827](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47488072827), commit `b0b6c2af641c12654983fde96ea65764562aa798`: all four jobs passed. [Comparison artifact](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47488072827/artifacts/15919591431) ZIP SHA-256 from upload log `61ebb2e84f42318b8b104b75b8080a19fe1e2cc189cf3f77c83611b40ed0c1d8`. Other artifact IDs and complete logged results in results.json; artifacts time-limited. Initial run 47487907843 failed legacy attention-name loading; successful retry maps exactly 48 names with full coverage of 328 tensors, no missing or unexpected tensors, strict=True. Both workers verified pinned Safetensors bytes and card declaration.

Exact grammar: 36 states, one unique state, three ambiguous states, no state for inconsistent observation; zero known-pixel violations, search 0.188–0.397 ms. Both neural workers rejected the inconsistent case before inference. Four independent condition/seed cases per neural method, identical noise across methods per case. Eight raw images and eight projected PNGs generated; PNG round-trip equality and observed-pixel preservation verified.

| Metric | Unguided | Guided |
|---|---:|---:|
| Mean raw observed-pixel MAE | 86.298 | 0.695 |
| Mean projected observed-pixel MAE | 0 | 0 |
| Mean projected nearest grammar MAE | 49.896 | 30.509 |
| Exact grammar admissions | 0/4 | 0/4 |
| Median generation time | 2310.66 ms | 2308.30 ms |

Peak RSS exact 45,740 KiB; diffusion 667,600 and 668,552 KiB. Guided raw MAE improved approximately 99.19%; hard projection enforces known pixels by construction, not physical truth. All eight generated proposals failed exact grammar admission; they remain unverified, not observed or derived geometry. Hidden truth error is not an acceptance criterion in ambiguous cases. Exact methods authoritative only in the finite grammar. The compact CIFAR-10 prior is out of domain, no photorealism, text conditioning, general inverse rendering or production deployment established. New CPU dependency profile and checkpoint/output terms remain deployment review gates. No new research phase; Step 18 not initiated.
