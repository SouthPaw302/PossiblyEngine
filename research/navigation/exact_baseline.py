"""Isolated exact-only process; no ONNX dependency or model load."""
import argparse,json,resource,time,statistics as st
from pathlib import Path
import numpy as np
from research.generation.fixture import admissible
from research.navigation.fixture import cases,manifest,SIGMA
def main():
    p=argparse.ArgumentParser();p.add_argument("--output",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    states,images,rows=cases();_,key=manifest(states,images,rows)
    elapsed=[];correct=0;contradictions=0
    for r in rows:
        t=time.perf_counter()
        ids=admissible(images,r["obs"],r["hard"])
        assert ids.tolist()==r["valid"]
        if len(ids):
            z=images[ids][:,r["soft"],:].astype(np.float64)-r["soft_obs"][r["soft"]]
            ll=-np.sum(z*z,axis=(1,2))/(2*SIGMA**2);w=np.exp(ll-ll.max());w/=w.sum()
            correct+=int(ids[np.argmax(w)]==r["truth_id"])
        else:contradictions+=1
        elapsed.append((time.perf_counter()-t)*1000)
    d={"fixture_sha256":key,"queries":len(rows),"satisfiable":len(rows)-contradictions,"truth_top1":correct,"certified_contradictions":contradictions,"median_ms":st.median(elapsed),"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    (out/"baseline.json").write_text(json.dumps(d,indent=2)+"\n");print("NAV_EXACT "+json.dumps(d))
if __name__=="__main__":main()
