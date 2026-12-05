import json,sys
from pathlib import Path
import numpy as np
root=Path(sys.argv[1])
rows={r["source"]:r for p in root.glob("*/result.json") for r in [json.loads(p.read_text())]}
assert set(rows)=={"srtm","copernicus","osm"} and all(r["status"]=="PASS_EXECUTION" for r in rows.values())
assert len({tuple(r["bbox"]) for r in rows.values()})==1
a,b=[json.loads((root/("earth-"+k)/"samples.json").read_text()) for k in ("srtm","copernicus")]
assert len(a)==len(b)==1681
assert all((x["lon"],x["lat"])==(y["lon"],y["lat"]) for x,y in zip(a,b))
pairs=np.array([(x["height_m"],y["height_m"]) for x,y in zip(a,b) if x["height_m"] is not None and y["height_m"] is not None])
assert len(pairs)>=1597
delta=pairs[:,1]-pairs[:,0]
# Raw values are not in a common vertical datum; do not call these errors.
report={"status":"PASS_BOUNDED_EARTH_COMPARISON","sources":rows,"paired_samples":len(pairs),"raw_height_difference_m":{"mean":float(delta.mean()),"median":float(np.median(delta)),"p05":float(np.quantile(delta,.05)),"p95":float(np.quantile(delta,.95)),"mean_absolute":float(np.abs(delta).mean())},"datum_alignment":"NOT_PERFORMED: EGM96 versus EGM2008; differences also include acquisition date, surface/vegetation and processing","policy":"preserve source layers, no fused terrain or survey-grade elevation claims; OSM separate ODbL layer"}
(root/"comparison.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print("EARTH_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
