"""Run the real local Nemotron guide on digest-validated empirical rows."""
import argparse,json,os,time
from pathlib import Path
from possibly.catalogue import load_layer
from possibly.guide import catalogue_answer
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--catalogues",default="out/gaia-catalogue")
    p.add_argument("--key",default="gaia-dr3")
    p.add_argument("--out",default="catalogue-guide-proof.json")
    a=p.parse_args()
    layer=load_layer(a.catalogues,a.key)
    if layer["origin"]!="empirical" or len(layer["rows"])<2:raise RuntimeError("Need two actual catalogue records")
    os.environ["POSSIBLY_CATALOGUE_LOCAL_MODEL"]="1"
    cases=[(0,"What is the source record distance in pc?"),(0,"What is the parallax and its uncertainty?"),(1,"What is the distance of this newly selected record? Is it exact?")]
    history=[]
    results=[]
    prior=None
    for index,question in cases:
        if prior!=index:history=[]
        started=time.monotonic()
        r=catalogue_answer(question,layer,index,history)
        proposal=r.get("model_proposal",{})
        expected={k:layer["rows"][index]["values"][k] for k in r["facts"]}
        passed=(r["mode"]=="catalogue-model" and proposal.get("record_id")==layer["rows"][index]["id"] and proposal.get("facts")==expected and r.get("model_fact_check")=="exact match")
        results.append({"case":len(results)+1,"model":r.get("model"),"mode":r["mode"],"exact_fact_match":passed,"rejection":r.get("model_rejection"),"fields":list(expected),"elapsed_seconds":round(time.monotonic()-started,3)})
        if passed:
            history.extend([{"role":"user","content":question},{"role":"assistant","content":proposal["explanation"][:500]}])
        prior=index
    proof={"status":"PASS_EMPIRICAL_NEMOTRON" if all(r["exact_fact_match"] for r in results) else "FAIL_EMPIRICAL_NEMOTRON","source_sha256":layer["source"]["content_sha256"],"cases":results,"scope":"exact record and field reproduction; not general scientific reasoning or training"}
    Path(a.out).write_text(json.dumps(proof,indent=2))
    print(json.dumps(proof))
    if proof["status"].startswith("FAIL"):raise SystemExit(1)
if __name__=="__main__":main()
