# Step 15 — verified bounded CPU visual retrieval

[Successful run 47485619155](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47485619155), experiment commit `2e548cd031cfba3f28a79d631fa977a5c153fda2`. All four model jobs and comparison job 145566597084 completed successfully. [Aggregate artifact](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47485619155/artifacts/15918017249) ZIP SHA-256 from upload log: `1e0e0a26c1d8a0a039cf7c29acb9711d1799db39bcd8e6811e7e010ec5047468`. Full logged aggregate and identities preserved in results.json; artifacts time limited.

| Candidate | Top-1 | Top-3 | Median warm ms | Peak RSS MiB |
|---|---:|---:|---:|---:|
| deterministic | 94.44% | 100.00% | 0.455 | 93.94 |
| siglip2 | 91.67% | 100.00% | 41.031 | 310.07 |
| clip | 83.33% | 97.22% | 18.553 | 288.36 |
| vit-logits | 83.33% | 91.67% | 33.428 | 292.89 |

Same fixture manifest for all jobs. Initial run 47485026443 failed CLIP's incorrect explicit license assumption; repaired run confirms both raw pinned card and Hub API license null, declared base openai/clip-vit-base-patch32. Weight bytes verified against LFS digest; exact processor and README SHA-256 recorded. Converted-weight lineage and distribution rights still unresolved. All converted models retain redistribution hold. No natural images, text-to-image or real-world physical validation. The handcrafted descriptor has fixture-specific assumptions, so its win is not general superiority. CPU runners may differ (ViT latency changed across runs); timing comparisons are descriptive. Recommend deterministic first for known geometric constraints, learned similarity optional for broader candidate proposals, never evidence authority. No new phase or Step 16 execution.

