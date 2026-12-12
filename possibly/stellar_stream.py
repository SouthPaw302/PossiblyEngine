"""Fixed-frame, locally cached stellar neighborhoods; no remote request during flight."""
import json,math,re
from functools import lru_cache
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from .catalogue import load_layer
from .contract import hash_bytes,check
from .presentation import marker_style

TILE=re.compile(r"gaia-dr([34])-tile-(0[0-9]|1[01])(-shell-01)?$")
SCALE=0.07
MAX_POINTS=768

def manifest_tiles(directory,release):
    p=Path(directory)/"manifest.json"
    if not p.is_file():return []
    m=json.loads(p.read_text())
    keys=[e for e in m["layers"] if TILE.fullmatch(e["key"]) and e["key"].startswith("gaia-"+release.lower()+"-")]
    check(len(keys)<=24 and len({e["key"] for e in keys})==len(keys),"invalid tile manifest")
    return sorted(keys,key=lambda e:e["key"])

@lru_cache(maxsize=4)
def index(directory,release,signature):
    entries=manifest_tiles(directory,release)
    if not entries:raise ValueError("No provisioned Gaia tiles")
    points=[];records=[];seen=set();provenance=[]
    for e in entries:
        d=load_layer(directory,e["key"]);provenance.append(dict(key=e["key"],sha256=e["sha256"],source_sha256=d["source"]["content_sha256"]))
        m=TILE.fullmatch(e["key"]);tile=int(m.group(2));shell=bool(m.group(3))
        for i,r in enumerate(d["rows"]):
            sid=int(r["id"])
            check(tile*(1<<59)<=sid<(tile+1)*(1<<59) and sid not in seen,"duplicate or invalid partition ID")
            seen.add(sid)
            xyz=[float(r["values"][k]) for k in ("x","y","z")]
            dist=np.linalg.norm(xyz)
            check(all(map(math.isfinite,xyz)) and (199.99999<=dist<=400.00001 if shell else dist<=200.00001),"invalid position")
            points.append(xyz);records.append((e["key"],i,r,marker_style("stellar",r,d["columns"])))
    a=np.array(points,dtype=float)
    return a,cKDTree(a),records,provenance

def neighborhood(directory,release,center,radius,limit=MAX_POINTS):
    check(release in ("DR3","DR4") and len(center)==3 and all(math.isfinite(v) and abs(v)<=600 for v in center),"invalid center")
    check(0<radius<=600 and 1<=limit<=MAX_POINTS,"invalid neighborhood")
    directory=Path(directory).resolve();entries=manifest_tiles(directory,release)
    signature=hash_bytes((directory/"manifest.json").read_bytes())
    stamps=tuple((e["key"],(directory/(e["key"]+".json")).stat().st_mtime_ns,(directory/(e["key"]+".json")).stat().st_size) for e in entries)
    a,tree,records,prov=index(str(directory),release,(signature,stamps))
    indexes=tree.query_ball_point(center,radius)
    indexes=sorted(indexes,key=lambda i:(float(np.linalg.norm(a[i]-center)),records[i][2]["id"]))
    from .stellar_reconstruction import photometry_context,color_sample,color_proxy
    ctx=photometry_context(directory)
    points=[]
    for i in indexes[:limit]:
        key,candidate,row,style=records[i]
        sample=color_sample(ctx,key,row["id"])
        style={**style,"color":color_proxy(sample["bp_rp"] if sample else None)}
        points.append(dict(id=row["id"],label=row["label"],xyz=(a[i]*SCALE).tolist(),selected=False,
                           style=style,key=key,candidate=candidate,distance_from_focus_pc=float(np.linalg.norm(a[i]-center))))
    return dict(schema="possibly.stellar-neighborhood.v1",release=release,center_pc=center,radius_pc=radius,
                matching=len(indexes),displayed=len(points),loaded_rows=len(records),tiles=len({TILE.fullmatch(p["key"]).group(2) for p in prov}),shards=len(prov),
                points=points,nearest=points[0] if points else None,provenance=prov,manifest_sha256=signature,
                display_scale_units_per_pc=SCALE,limitations="Selected high-SNR bounded catalogue partitions within up to 400 pc, not full sky census; positions estimated at catalogue epochs; visual sizes illustrative.")
