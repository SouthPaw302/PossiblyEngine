# Step 22 — bounded visual reconstruction dataset evidence

[Run 47503531036](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47503531036), all four jobs passed, experiment commit `02e4a42580cb73a330cf7eeacb02ab2383715c1c`. [Comparison artifact](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47503531036/artifacts/15925886211), ZIP SHA-256 `71b45647f30b35ae69f63a93aa3e235926daa4fe9bd7025762d1861c6a3c2f01` from upload log. Complete aggregate, receipts, per-asset attribution and mask digests in results.json.

| Source | Verified result |
|---|---|
| COCO | 5,000 images indexed, 80 categories, 36,781 annotations, 12 masks from six categories; zero photo bytes retrieved |
| Objaverse | 5,000 metadata entries, 77 bounded candidate assets, 2 meshes acquired and verified, zero rejected candidates before quota |
| ShapeNet | manual gate confirmed; zero asset bytes downloaded, HOLD_NO_ASSET_ACCESS |

COCO synthetic extrusions give identical front masks at depths 8 and 16 for all 12 masks. Objaverse crate and box (CC BY 4.0, attribution in results.json) each have 24 vertices and 12 triangles. Both are box-like and share normalized silhouettes; not a diverse geometry benchmark. Each original/half-depth pair has front IoU 1.0 and side IoU 0.5054945. Thus all 14 constructed single-view ambiguity examples and 2 side-view discrimination examples passed, not evidence of general inverse reconstruction. Two-dimensional annotations do not measure 3D depth; authored meshes do not represent verified physical geometry; no metric scale. ShapeNet policy verification is not asset execution. No general image-to-3D solver, broad license clearance or reconstruction benchmark claimed. Raw assets not committed; derived masks time-limited. Step 23 not initiated.
