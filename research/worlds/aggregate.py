"""Re-read artifacts; verify cross-worker generator identity and independently recompute metrics."""
import json,sys,math
from pathlib import Path
import numpy as np
from world import VERSION,field,point,digest,mesh,verify_mesh,dump
root=Path(sys.argv[1])
runs={r["mode"]:r for p in root.glob("*/result.json") for r in [json.loads(p.read_text())]}
assert set(runs)=={"terrain","paths","navigation","wave"} and all(r["status"]=="PASS_EXECUTION" and r["generator"]==VERSION for r in runs.values())
terrain=runs["terrain"];paths=runs["paths"];nav=runs["navigation"];wave=runs["wave"]
assert terrain["worlds"]==len(terrain["rows"])==12 and paths["cases"]==len(paths["rows"])==12 and nav["cases"]==len(nav["rows"])==30
for r in terrain["rows"]:
    h=np.load(root/"world-terrain"/f'height-{r["seed"]}-{r["size"]}.npy',allow_pickle=False)
    assert digest(h)==r["height_sha256"] and np.array_equal(h,field(r["seed"],r["size"]))
    v,f=mesh(h);assert verify_mesh(h,v,f)==r["mesh"]
for r in paths["rows"]:
    h=np.load(root/"world-terrain"/f'height-{r["seed"]}-64.npy',allow_pickle=False)
    for key in ("astar_path","dijkstra_path"):
        p=r[key];assert p[0]==r["start"] and p[-1]==r["goal"] and all(0<=y<64 and 0<=x<64 for y,x in p)
        assert all(abs(a[0]-b[0])+abs(a[1]-b[1])==1 for a,b in zip(p,p[1:]))
        assert sum(1+abs(int(h[tuple(a)])-int(h[tuple(b)])) for a,b in zip(p,p[1:]))==r["cost"]
coords=nav["coordinate_probes"]
table=np.array([[point(s,*p) for p in coords] for s in range(nav["states"])],dtype=np.int32)
assert digest(table)==nav["table_sha256"]
for r in nav["rows"]:
    v=r["values"];got=np.flatnonzero(np.all(table[:,:len(v)]==v,axis=1)).tolist()
    assert got==r["candidate_seeds"] and len(got)==r["count"]
for r in wave["rows"]:
    n=r["n"];x=np.arange(n)/n;y=x[:,None];u0=np.sin(2*np.pi*x)[None,:]*np.cos(4*np.pi*y)
    u=np.load(root/"world-wave"/f"wave-{n}.npy",allow_pickle=False)
    assert u.shape==(n,n) and np.isfinite(u).all()
    err=float(np.sqrt(np.mean((u-u0*np.cos(2*np.pi*np.sqrt(5)*.25))**2)))
    assert abs(err-r["l2_error"])<1e-12
    theta=2*math.asin(r["dt"]*n*math.sqrt(math.sin(math.pi/n)**2+math.sin(2*math.pi/n)**2))
    assert np.max(np.abs(u-u0*np.cos(theta*r["steps"])))<1e-10
assert all(1.8<x<2.2 for x in wave["convergence_orders"])
from collections import Counter
report={"status":"PASS_BOUNDED_SYNTHETIC_WORLDS","worlds":terrain["worlds"],"terrain_cells":terrain["cells"],"terrain_triangles":sum(r["mesh"]["triangles"] for r in terrain["rows"]),"path_cases":paths["cases"],"seed_states":nav["states"],"navigation_cases":nav["cases"],"navigation_status_counts":dict(Counter(r["status"] for r in nav["rows"])),"wave_grid_sizes":[r["n"] for r in wave["rows"]],"wave_convergence_orders":wave["convergence_orders"],"runs":runs,"policy":"synthetic finite world grammar and manufactured physical model; no real-world evidence, open-ended generation, full physics, native gameplay or universal solver claims"}
dump(root/"comparison.json",report)
# Compact CI log: full route/candidate arrays retained only in aggregate artifact.
receipt={**report,"runs":{k:{**v,"rows":[{a:b for a,b in r.items() if a not in ("astar_path","dijkstra_path","candidate_seeds")} for r in v["rows"]]} for k,v in runs.items()}}
print("WORLD_COMPARISON "+json.dumps(receipt,sort_keys=True),flush=True)
