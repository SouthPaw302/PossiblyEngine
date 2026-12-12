"""Private empirical qualification: check every returned candidate against source data."""
import argparse,json,math
from pathlib import Path
import numpy as np
from possibly.catalogue import load_layer
from possibly.contract import check
from possibly.scientific_store import ScientificStore
from possibly.cross_catalogue import index,FAMILIES,ARCSEC,direction
def qualify(db,out):
    out.mkdir(mode=0o700,parents=True,exist_ok=True)
    with ScientificStore(db,create=False) as s:
        proof=s.audit();bundle=s.snapshot(out/"views")
    idx=index(bundle);counts={k:len(idx.groups[k]) for k in FAMILIES}
    check(all(counts.values()),"missing family")
    pairs={};sources=0;edges=0;no_candidates=0;truncated=0;exemplars=[]
    # Exhaustively examine HYG, host rows, Roman detections, and a deterministic
    # bounded stride of the much larger Gaia releases. No invented match quota.
    for k in FAMILIES:
        selected=idx.groups[k][::16] if k.startswith("gaia-") else idx.groups[k]
        for obj in selected:
            q=idx.lookup(obj.key,obj.ordinal);sources+=1
            if q["status"]=="NO_CANDIDATES_IN_SAMPLE":no_candidates+=1
            sv=idx.selected[(obj.key,obj.ordinal)][1]
            for g in q["groups"]:
                truncated+=int(g["truncated"])
                pair=k+"->"+g["family"]
                stats=pairs.setdefault(pair,dict(sources_with_candidates=0,angular_candidates=0,retained=0))
                stats["sources_with_candidates"]+=int(g["matching"]>0);stats["angular_candidates"]+=g["matching"]
                stats["retained"]+=len(g["candidates"]);edges+=len(g["candidates"])
                for c in g["candidates"]:
                    target=c["target"];entry,tv=idx.selected[(target["key"],target["candidate"])]
                    # Independent chord formula, stable for small separations.
                    arc=2*math.asin(min(1,float(np.linalg.norm(sv-tv))/2))*ARCSEC
                    check(abs(arc-c["separation_arcsec"])<1e-7 and arc<=30.0000001,"angular replay")
                    check(entry.ref()==target and not c["identity_confirmed"],"provenance or false match")
                    if k=="roman-wfi-sources" or g["family"]=="roman-wfi-sources":check(c["distance_difference_pc"] is None,"invented Roman depth")
                if g["candidates"] and not any(e["pair"]==pair for e in exemplars):
                    exemplars.append(dict(pair=pair,source=q["source"],candidate=g["candidates"][0]))
    check(sources>10000 and edges>0,"no empirical candidate evidence")
    receipt=dict(proof,status="PASS_CROSS_CATALOGUE",families=counts,queried_sources=sources,retained_candidates=edges,no_candidates=no_candidates,truncated_groups=truncated,pairs=pairs)
    (out/"cross-catalogue-proof.json").write_text(json.dumps(receipt,sort_keys=True,indent=2))
    (out/"cross-catalogue-examples.json").write_text(json.dumps(exemplars,sort_keys=True,indent=2))
    print(json.dumps(receipt,sort_keys=True))
def main():
    p=argparse.ArgumentParser();p.add_argument("db",type=Path);p.add_argument("out",type=Path);a=p.parse_args();qualify(a.db,a.out)
if __name__=="__main__":main()
