# Step 19 — bounded real-world geographic intake evidence

[Run 47489056557](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47489056557), all four jobs passed, experiment commit `7d414ee5eeeba52533a553a7eb2d513e5dc97a92`. [Aggregate artifact](https://github.com/SouthPaw302/PossiblyEngine/actions/runs/47489056557/artifacts/15920056274), ZIP SHA-256 `a4240c1127f92cdfcd76a309894af9d4f5bb834b151bc417329519fd67f69383` from upload log. Complete logged source receipts, checksums, metadata and aggregate in results.json. Raw source files not published. Sample artifacts time-limited.

| Source | Download bytes | Valid samples / records |
|---|---:|---|
| NASA SRTM GL1 via OpenTopography | 17780548 | 1681/1681 valid, 3601 x 3601 tile |
| Copernicus GLO-30 | 44224717 | 1681/1681 valid, 3600 x 3600 tile |
| OpenStreetMap | 2779475 | 8440 nodes (7541 inside bbox), 1908 ways, 45 relations |

Raster spacing ~25.17 m east-west and 30.82 m north-south at ROI. 17 independent sample replays per elevation source. SRTM sample range 639–693 m, Copernicus 636.679–692.347 m. Raw Copernicus minus SRTM mean -1.595 m, mean absolute 2.590 m, 5th–95th percentile -6.242 to 3.208 m. These are not accuracy estimates: provider-declared EGM96 and EGM2008 heights not transformed into a common datum. Surface/vegetation/acquisition and processing differences remain. OSM 1092 complete highway-tagged ways, no missing node references among those ways; summed whole returned way lengths 67.392 km, not unique road network length, coverage or routing correctness. Copyright and source terms in sources.json. OSM ODbL retained separately; release-specific licensing and dependency review open. This is regional acquisition and validation only, no global inventory or fused 3D terrain demonstrated. Step 20 not initiated.
