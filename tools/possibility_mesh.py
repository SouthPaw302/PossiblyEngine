"""Twenty disjoint synthetic search partitions using existing NeuralMesh identity/digest."""
import argparse,json,os
from pathlib import Path
from decimal import Decimal
from possibly.inverse import forward,fmt,reconstruct
from possibly.contract import check
from neural_mesh.swarm20 import NODES
from neural_mesh.mesh import digest
CASES={"artifact":[("front_width","2"),("front_height","3")],"math":[("norm2","5")],"molecule":[("range_a2","3"),("range_b2","3"),("range_c2","3")]}
def rows(model):
    return [{k:fmt(v) for k,v in r.items()} for r in forward(model)]
def work(index):
    check(0<=index<len(NODES),"invalid worker")
    data={}
    for model,obs in CASES.items():
        universe=rows(model)
        indices=list(range(index,len(universe),len(NODES)))
        selected=[i for i in indices if all(Decimal(universe[i][k])==Decimal(v) for k,v in obs)]
        data[model]={"input_sha256":digest({"rows":universe,"observations":obs}),"visited":indices,"admitted":selected}
    return {"schema":"possibly.mesh-search.v1","node":NODES[index],"index":index,"run_id":os.environ.get("GITHUB_RUN_ID","local"),"results":data}
def merge(folder):
    files=list(Path(folder).rglob("worker.json"))
    receipts=[json.loads(x.read_text()) for x in files]
    check(len(receipts)==20 and {r["index"] for r in receipts}==set(range(20)),"incomplete or duplicate partitions")
    # Recompute each partition independently; no false coverage from worker claims.
    for r in receipts:check(r==work(r["index"]),"worker replay mismatch")
    cases=[]
    for model,obs in CASES.items():
        universe=rows(model);visited=[i for r in receipts for i in r["results"][model]["visited"]];admitted=sorted(i for r in receipts for i in r["results"][model]["admitted"])
        check(sorted(visited)==list(range(len(universe))),"coverage mismatch")
        q=reconstruct(model,[dict(variable=k,value=v,kind="exact",sigma=None) for k,v in obs])
        check(q["solver"]["complete"] and [universe[i] for i in admitted]==q["solver"]["candidates"],"native solver mismatch")
        cases.append(dict(model=model,visited=len(visited),admitted=len(admitted),state_id=q["state_id"],receipt_id=q["receipt_id"]))
    return dict(status="PASS_DISTRIBUTED_EXACT_SEARCH",run_id=os.environ.get("GITHUB_RUN_ID","local"),workers=20,neuralmesh_revision="35f0d23a4eb0d45d3e423d1c741532cbcb04c719",cases=cases,limitations="Synthetic exact finite shards; no remote model inference or autonomous worker service.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--index",type=int);p.add_argument("--merge",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    q=merge(a.merge) if a.merge else work(a.index)
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(q,indent=2));print(q)
if __name__=="__main__":main()
