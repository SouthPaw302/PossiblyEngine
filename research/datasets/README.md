# 0.09.3–0.09.4: independent dataset sources
Gaia is an optional provider, not a core dependency. Live Gaia queries removed from automatic replay; do not continue querying congested archives without explicit scope. Existing proof preserved.
| Source | Domain | Access and terms |
|---|---|---|
| HYG v4.1 | Nearby and bright stars | Static CSV, fixed archived revision. David Nash/Astronomy Nexus, CC BY-SA 4.0. Keep source attribution and share-alike for adapted database. https://github.com/astronexus/HYG-Database/blob/main/hyg/README.md |
| NASA Exoplanet Archive PSCompPars | Confirmed planets | Bounded TAP; composite literature values, not all parameters observed directly. https://exoplanetarchive.ipac.caltech.edu/docs/acknowledge.html ; research use with acknowledgements and references. No public raw mirror in this experiment. |
| JPL Horizons / SPICE | Time-dependent solar system geometry | https://ssd.jpl.nasa.gov/ephem.html ; use pinned kernels and reference frame/time scale metadata. Candidate. |
| SDSS | Galaxies and spectra | https://www.sdss.org/dr20/data_access/get_data/ ; candidate. |
| DESI | Extragalactic structure | https://data.desi.lbl.gov/doc/access/ ; candidate. |
HYG is heterogeneous, not volume-complete. Missing/dubious distances >=100000 pc excluded. Epoch/equinox 2000, equatorial Cartesian x toward equinox, z toward north celestial pole. Do not treat missing radial velocities as observed zeros or propagate absent data. Use original distances and positions, no false precision or claim of a complete census. HYG derived state output carries attribution/CC BY-SA 4.0; core code remains separate and unlicensed pending owner selection.
NASA composite data may combine heterogeneous estimates; retain nulls, do not infer habitability from radius or orbit alone. 
