"""Local native navigator bridge. Python remains the sole solver/evidence writer."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from .contract import canonical, check, decimal, identity, hash_bytes, envelope, ContractError
from .store import Store
from .solver import solve, method, save_receipt
from research.worlds.world import point
from math import isfinite

SCHEMA="possibly.navigator.v1"
DOMAINS=("terrain","stellar")
T0="2026-12-09T00:00:00Z"
PROBES=((3,7),(19,11),(29,27))
# Authored synthetic fixtures, not a catalogue or observations of actual stars.
STARS=[
    {"id":"A","x":"-4","y":"2","z":"1","magnitude":"3"},
    {"id":"B","x":"1","y":"-2","z":"3","magnitude":"1"},
    {"id":"C","x":"3","y":"4","z":"-2","magnitude":"5"},
    {"id":"D","x":"-2","y":"-3","z":"-4","magnitude":"3"},
    {"id":"E","x":"5","y":"0","z":"2","magnitude":"2"},
    {"id":"F","x":"0","y":"5","z":"4","magnitude":"4"},
    {"id":"G","x":"-5","y":"1","z":"-3","magnitude":"2"},
]
def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00","Z")
def rights():
    return {"license":"owner-authored-research","terms":"Synthetic demonstration only; no distribution license inferred.","attribution":"PossiblyEngine synthetic fixture","disposition":"research_allowed"}
def finite(vals,unit):
    return {"unit":unit,"domain":{"kind":"finite","values":[str(x) for x in sorted(set(vals))]}}
def setup(store,domain):
    check(domain in DOMAINS,"unknown navigator domain")
    if domain=="terrain":
        rows=[{"seed":str(s),**{f"h{i}":str(point(s,*p)) for i,p in enumerate(PROBES)}} for s in range(64)]
        variables={"seed":finite(range(64),"1"),**{f"h{i}":finite(range(101),"arbitrary") for i in range(3)}}
        fields=[{"name":f"h{i}","label":f"Height at ({x}, {y})","unit":"arbitrary"} for i,(x,y) in enumerate(PROBES)]
        axes=[{"name":x,"unit":"arbitrary"} for x in "xyz"]
        title="Procedural terrain"; description="64 deterministic terrain seeds; integer height probes; synthetic units."
    else:
        rows=[{"index":str(i),**{k:r[k] for k in ("x","y","z","magnitude")}} for i,r in enumerate(STARS)]
        variables={"index":finite(range(len(rows)),"1"),**{k:finite([int(r[k]) for r in STARS],"pc" if k!="magnitude" else "mag") for k in ("x","y","z","magnitude")}}
        fields=[{"name":k,"label":k.upper() if k!="magnitude" else "Apparent magnitude (synthetic)","unit":variables[k]["unit"]} for k in ("x","y","z","magnitude")]
        axes=[{"name":x,"unit":"pc"} for x in "xyz"]
        title="Synthetic stellar field";description="Seven authored stellar markers; illustrative parsec coordinates, not HYG or real stellar measurements."
    config={"rows":rows}
    frame=store.append(envelope("frame",{"name":"navigator-"+domain,"definition":description,"axes":axes,"handedness":"right","epoch":None,"time_scale":None}))
    sp=store.append(envelope("space",{"name":"navigator-"+domain,"frame_id":frame,"variables":variables,"generator":method("finite-rows-v1",config),"predicates":[],"prior":method("uniform-finite",{}),"likelihood":method("independent-gaussian",{}),"budget":{"max_candidates":4096,"timeout_ms":5000}}))
    root=store.append(envelope("state",{"space_id":sp,"parent_id":None,"evidence_ids":[],"assignments":{},"created_utc":T0,"note":"Initial synthetic demonstration"}))
    return sp,root,config,fields,title,description
def snapshot(store,domain,state_id=None,candidate=0,limit=None):
    sp,root,config,fields,title,description=setup(store,domain)
    state_id=state_id or root
    state=store.get(state_id)
    check(state is not None and state["kind"]=="state" and state["body"]["space_id"]==sp,"state/domain mismatch")
    r=solve(store,state_id,"posterior",config,limit=limit)
    rid=save_receipt(store.path.parent/"solver-receipts",r)
    choices=r.get("candidates",[])
    selected=None
    if choices:
        check(type(candidate) is int and 0<=candidate<len(choices),"candidate selection out of range")
        selected=choices[candidate]
    evidence=[]
    for eid in state["body"]["evidence_ids"]:
        b=store.get(eid)["body"]
        evidence.append({"id":eid,"record":b,"sources":[store.get(i)["body"] for i in b["sources"]]})
    history=[{"id":i,"created_utc":s["body"]["created_utc"],"note":s["body"]["note"]} for i,s in store.history(state_id)]
    geometry={"kind":domain,"terrain":None,"stars":[]}
    if domain=="terrain" and selected is not None:
        seed=int(selected["seed"])
        geometry["terrain"]={"seed":seed,"size":32,"heights":[[point(seed,x,y) for x in range(32)] for y in range(32)],"probes":[list(p) for p in PROBES]}
    elif domain=="stellar":
        admitted={int(c["index"]) for c in choices}
        geometry["stars"]=[{**s,"admitted":i in admitted,"selected":selected is not None and int(selected["index"])==i} for i,s in enumerate(STARS)]
    return {"schema":SCHEMA,"domain":domain,"title":title,"description":description,"state_id":state_id,"root_id":root,"state":state,"space":store.get(sp),"frame":store.get(store.get(sp)["body"]["frame_id"]),"receipt_id":rid,"solver":r,"fields":fields,"selected_index":candidate if selected is not None else None,"selected":selected,"evidence":evidence,"history":history,"geometry":geometry}
def observe(store,domain,state_id,variable,value,kind,sigma=None,*,timestamp=None):
    sp,root,config,fields,_,_=setup(store,domain)
    state=store.get(state_id)
    check(state is not None and state["kind"]=="state" and state["body"]["space_id"]==sp,"state/domain mismatch")
    allowed={f["name"]:f["unit"] for f in fields}
    check(variable in allowed,"unknown observation variable")
    decimal(value)
    check(kind in ("exact","stddev"),"unsupported uncertainty")
    uncertainty={"kind":kind}
    if kind=="stddev":
        check(sigma is not None and decimal(sigma)>0,"positive sigma required");uncertainty["sigma"]=sigma
    else:check(sigma is None,"unexpected sigma")
    stamp=now() if timestamp is None else timestamp
    input_record={"space_id":sp,"parent_id":state_id,"variable":variable,"value":value,"unit":allowed[variable],"uncertainty":uncertainty,"origin":"synthetic"}
    source=envelope("source",{"origin":"synthetic","locator":"navigator:manual-synthetic-input","revision":"1","content_sha256":hash_bytes(canonical(input_record)),"retrieved_utc":stamp,"rights":rights()})
    eid=envelope("evidence",{"space_id":sp,"frame_id":store.get(sp)["body"]["frame_id"],"variable":variable,"unit":allowed[variable],"class":"observation","origin":"synthetic","value":value,"uncertainty":uncertainty,"sources":[identity(source)],"parents":[],"method":None,"model":None,"note":"User-entered demonstration constraint; not real-world measurement."})
    child=envelope("state",{"space_id":sp,"parent_id":state_id,"evidence_ids":sorted(set(state["body"]["evidence_ids"]+[identity(eid)])),"assignments":{},"created_utc":stamp,"note":"Added "+variable+" "+kind+" constraint"})
    ids=store.append_many([source,eid,child])
    return snapshot(store,domain,ids[-1])
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True);p.add_argument("--domain",required=True)
    p.add_argument("--filter",nargs=3,metavar=("COLUMN","OP","VALUE"))
    p.add_argument("--state");p.add_argument("--candidate",type=int,default=0);p.add_argument("--limit",type=int)
    p.add_argument("--observe",nargs=2,metavar=("VARIABLE","VALUE"));p.add_argument("--kind",choices=("exact","stddev"),default="exact");p.add_argument("--sigma")
    a=p.parse_args()
    try:
        path=Path(a.db);path.parent.mkdir(parents=True,exist_ok=True)
        with Store(path) as store:
            if a.domain.startswith("catalogue-"):
                from .catalogue import load_layer,packet
                check(not a.observe and a.limit is None,"catalogue mode is read-only; use filters")
                directory=os.environ.get("POSSIBLY_CATALOGUE_DIR")
                check(bool(directory),"catalogue bundle not configured")
                layer=load_layer(directory,a.domain.removeprefix("catalogue-"))
                filters=[]
                if a.filter:
                    col,op,val=a.filter
                    check(col in layer["columns"],"unknown filter column")
                    filters=[{"column":col,"op":op,"value":val,"unit":layer["columns"][col]}]
                r=packet(store,layer,a.candidate,filters)
            elif a.observe:
                check(a.state is not None,"observation requires parent snapshot")
                r=observe(store,a.domain,a.state,*a.observe,a.kind,a.sigma)
            else:r=snapshot(store,a.domain,a.state,a.candidate,a.limit)
        print(canonical(r).decode("ascii"))
    except (ContractError,ValueError,TypeError) as exc:
        print(json.dumps({"schema":SCHEMA,"error":str(exc)[:500]}));raise SystemExit(2)
if __name__=="__main__":main()
