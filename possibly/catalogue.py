"""Bounded, provenance-preserving domain catalogues. No automatic remote intake."""
from __future__ import annotations
from pathlib import Path
from decimal import Decimal
import re
from .contract import canonical,parse,identity,hash_bytes,check,decimal,envelope,exact_keys,unit,sha,utc
from .solver import method,solve,save_receipt
SCHEMA="possibly.catalogue.v1"
MAX_ROWS=4096
KEY=re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
def number(v):
    if v is None:return None
    check(type(v) in (int,float,Decimal,str),"invalid numeric input")
    x=Decimal(str(v));check(x.is_finite() and abs(x)<Decimal("1e30") and x.adjusted()>=-100,"numeric range")
    s=format(x,"f")
    if "." in s:s=s.rstrip("0").rstrip(".")
    if x==0:s="0"
    decimal(s);return s
def validate_layer(d):
    exact_keys(d,{"schema","key","title","frame","columns","origin","evidence_class","source","limitations","rows"})
    check(d["schema"]==SCHEMA and isinstance(d["key"],str) and KEY.fullmatch(d["key"]),"layer identity")
    check(d["origin"] in ("empirical","computed","authored","synthetic"),"layer origin")
    check(d["evidence_class"] in ("derived","proposal"),"layer evidence class")
    check(d["origin"]!="computed" or d["evidence_class"]=="proposal","computed layer cannot be promoted")
    for k in ("title","frame","limitations"):check(isinstance(d[k],str) and 0<len(d[k])<=4096,"layer metadata")
    src=d["source"];exact_keys(src,{"locator","revision","content_sha256","retrieved_utc","license","terms","attribution","artifact_sha256"})
    sha(src["content_sha256"]);sha(src["artifact_sha256"]);utc(src["retrieved_utc"])
    check(all(isinstance(src[k],str) and src[k].strip() for k in ("locator","revision","license","terms","attribution")),"source metadata")
    check(src["license"] in {"CC0-1.0","CC-BY-4.0","CC-BY-SA-4.0","ODbL-1.0","NASA-archive-source-terms","SRTM-product-terms","Copernicus-GLO30-product-terms","PubChem-source-terms","owner-authored-research","CC-BY-NC-3.0-IGO"},"source license hold")
    if src["license"]=="CC-BY-NC-3.0-IGO":
        check((d["key"] in ("gaia-dr3","gaia-dr4") or re.fullmatch(r"gaia-dr[34]-tile-(?:0[0-9]|1[01])(?:-shell-01)?",d["key"])) and "noncommercial" in src["terms"].lower(),"Gaia research-only license gate")
    columns=d["columns"];check(type(columns) is dict and 0<len(columns)<=16,"columns")
    for u in columns.values():unit(u)
    rows=d["rows"];check(type(rows) is list and 0<len(rows)<=MAX_ROWS,"layer row cap")
    ids=set()
    for row in rows:
        exact_keys(row,{"id","label","values","note"});check(type(row["id"]) is str and row["id"] and row["id"] not in ids,"duplicate row")
        ids.add(row["id"])
        check(type(row["label"]) is str and len(row["label"])<=256 and type(row["note"]) is str and len(row["note"])<=4096,"row metadata")
        exact_keys(row["values"],set(columns))
        for v in row["values"].values():
            if v is not None:decimal(v)
    canonical(d);return d
def write_layer(directory,d):
    validate_layer(d)
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    path=directory/(d["key"]+".json")
    check(not path.exists(),"layer already exists; use a new import directory")
    path.write_bytes(canonical(d))
    return {"key":d["key"],"title":d["title"],"sha256":hash_bytes(path.read_bytes()),"rows":len(d["rows"])}
def load_layer(directory,key):
    check(type(key) is str and KEY.fullmatch(key),"invalid layer key")
    directory=Path(directory)
    check((directory/"manifest.json").is_file(),"catalogue unavailable: import a verified bundle first")
    m=parse((directory/"manifest.json").read_bytes())
    entry=next((e for e in m["layers"] if e["key"]==key),None)
    check(entry is not None,"unavailable layer")
    path=directory/(key+".json");check(path.is_file(),"layer missing")
    raw=path.read_bytes();check(hash_bytes(raw)==entry["sha256"],"layer digest mismatch")
    d=validate_layer(parse(raw));check(d["key"]==key and len(d["rows"])==entry["rows"],"layer manifest mismatch")
    return d
def query(d,filters=()):
    """Three-valued exact catalogue filtering; not proof of real-world absence."""
    checks=[]
    for f in filters:
        exact_keys(f,{"column","op","value","unit"})
        c=f["column"];check(c in d["columns"] and f["unit"]==d["columns"][c],"filter unit mismatch")
        check(f["op"] in ("eq","le","ge","lt","gt","ne"),"unknown filter operator")
        checks.append((c,f["op"],decimal(f["value"])))
    yes=[];unknown=[];no=[]
    for i,r in enumerate(d["rows"]):
        outcomes=[]
        for c,op,v in checks:
            x=r["values"][c]
            if x is None:outcomes.append(None);continue
            x=decimal(x)
            outcomes.append({"eq":x==v,"ne":x!=v,"le":x<=v,"ge":x>=v,"lt":x<v,"gt":x>v}[op])
        (no if False in outcomes else unknown if None in outcomes else yes).append(i)
    return {"matches":yes,"unknown":unknown,"excluded":no}
def source_record(d):
    s=d["source"]
    return envelope("source",{"origin":d["origin"],"locator":s["locator"],"revision":s["revision"],"content_sha256":s["content_sha256"],"retrieved_utc":s["retrieved_utc"],"rights":{"license":s["license"],"terms":s["terms"],"attribution":s["attribution"],"disposition":"research_allowed"}})
def selection(store,d,index):
    """Persist selected row as an immutable typed reference, not a measurement."""
    check(type(index) is int and 0<=index<len(d["rows"]),"selection outside layer")
    row=d["rows"][index];digest=hash_bytes(canonical(d));src=store.append(source_record(d))
    axes=[{"name":n,"unit":u} for n,u in d["columns"].items()]
    frame=store.append(envelope("frame",{"name":"catalogue-"+d["key"],"definition":d["frame"]+"; normalized layer SHA256 "+digest,"axes":axes,"handedness":"not_applicable","epoch":None,"time_scale":None}))
    config={"layer_sha256":digest,"row_id":row["id"]}
    sp=store.append(envelope("space",{"name":"catalogue-row-"+d["key"],"frame_id":frame,"variables":{n:{"unit":u,"domain":{"kind":"unbounded"}} for n,u in d["columns"].items()},"generator":method("catalogue-reference-v1",config),"predicates":[],"prior":None,"likelihood":None,"budget":{"max_candidates":1,"timeout_ms":1000}}))
    ids=[];assign={}
    for n,v in row["values"].items():
        missing=v is None
        e=envelope("evidence",{"space_id":sp,"frame_id":frame,"variable":n,"unit":d["columns"][n],"class":"unknown" if missing else d["evidence_class"],"origin":"unknown" if missing else d["origin"],"value":v,"uncertainty":{"kind":"unknown"},"sources":[] if missing else [src],"parents":[],"method":None if missing else method("catalogue-adapter-v1",config),"model":None,"note":"Provider value missing; not zero." if missing else "Source record "+row["id"]+"; "+row["note"]})
        eid=store.append(e);ids.append(eid)
        if not missing:assign[n]=eid
    sid=store.append(envelope("state",{"space_id":sp,"parent_id":None,"evidence_ids":sorted(ids),"assignments":assign,"created_utc":d["source"]["retrieved_utc"],"note":d["title"]+" / "+row["id"]}))
    return sid
def search(store,d,filters=()):
    """Independently replay definite matching indices using Step 26 exact solver."""
    q=query(d,filters);digest=hash_bytes(canonical(d))
    frame=store.append(envelope("frame",{"name":"index-"+d["key"],"definition":"Catalogue row index; "+digest,"axes":[{"name":"index","unit":"1"}],"handedness":"not_applicable","epoch":None,"time_scale":None}))
    vals=[str(i) for i in range(len(d["rows"]))]
    config={}
    preds=[{"id":"definite-matches","operator":"in_set","variables":["index"],"parameters":{"values":[str(i) for i in q["matches"]]}}] if filters else []
    sp=store.append(envelope("space",{"name":"search-"+d["key"],"frame_id":frame,"variables":{"index":{"unit":"1","domain":{"kind":"finite","values":vals}}},"generator":method("cartesian-v1",config),"predicates":preds,"prior":None,"likelihood":None,"budget":{"max_candidates":MAX_ROWS,"timeout_ms":30000}}))
    sid=store.append(envelope("state",{"space_id":sp,"parent_id":None,"evidence_ids":[],"assignments":{},"created_utc":d["source"]["retrieved_utc"],"note":"Definite catalogue match indices; unknowns excluded from proof."}))
    r=solve(store,sid,"finite",config);check(r["complete"] and [int(x["index"]) for x in r["candidates"]]==q["matches"],"catalogue solver mismatch")
    return {**q,"query_state_id":sid,"receipt_id":save_receipt(store.path.parent/"solver-receipts",r),"solver":r,"layer_sha256":digest,"status":"unknown_matches_possible" if q["unknown"] else "bounded_catalogue_result"}

def packet(store,d,candidate=0,filters=()):
    q=search(store,d,filters)
    indexes=q["matches"]
    selected=None;selected_state=None;evidence=[]
    if indexes:
        check(type(candidate) is int and 0<=candidate<len(indexes),"candidate selection out of range")
        index=indexes[candidate];selected=d["rows"][index];sid=selection(store,d,index)
        selected_state=store.get(sid)
        for eid in selected_state["body"]["evidence_ids"]:
            b=store.get(eid)["body"]
            evidence.append({"id":eid,"record":b,"sources":[store.get(i)["body"] for i in b["sources"]]})
    # No fabricated geometry for summaries, intervals, or geographic grids.
    # Cartesian point preview only; display normalization is not unit conversion.
    points=[]
    spatial=all(n in d["columns"] for n in ("x","y","z")) and len({d["columns"][n] for n in ("x","y","z")})==1
    if spatial:
        # Bounded view sample, keep selected point even outside initial 256.
        sample=indexes[:256]
        if indexes and indexes[candidate] not in sample:sample=sample[:255]+[indexes[candidate]]
        vectors=[(i,[Decimal(d["rows"][i]["values"][n]) for n in ("x","y","z")]) for i in sample if all(d["rows"][i]["values"][n] is not None for n in ("x","y","z"))]
        if vectors:
            lo=[min(v[j] for _,v in vectors) for j in range(3)];hi=[max(v[j] for _,v in vectors) for j in range(3)]
            center=[(a+b)/2 for a,b in zip(lo,hi)];scale=max(max(b-a for a,b in zip(lo,hi)),Decimal("0.000001"))
            for i,v in vectors:
                coords=[number(round((x-c)*24/scale,8)) for x,c in zip(v,center)]
                points.append({"id":d["rows"][i]["id"],"xyz":coords,"selected":bool(indexes and i==indexes[candidate])})
    solver=q["solver"];state=store.get(q["query_state_id"])
    return {"schema":"possibly.navigator.v1","domain":"catalogue-"+d["key"],"title":d["title"],"description":d["limitations"]+" Source frame: "+d["frame"],"state_id":q["query_state_id"],"root_id":q["query_state_id"],"state":state,"space":store.get(state["body"]["space_id"]),"frame":{"body":{"definition":d["frame"]}},"receipt_id":q["receipt_id"],"solver":solver,"fields":[{"name":n,"label":n,"unit":u} for n,u in d["columns"].items()],"selected_index":candidate if selected else None,"selected":selected,"selected_state":selected_state,"selected_state_id":identity(selected_state) if selected_state else None,"evidence":evidence,"history":[{"id":q["query_state_id"],"note":"Bounded catalogue query"}],"geometry":{"kind":"catalogue","terrain":None,"stars":[],"points":points},"catalogue":{"source":d["source"],"layer_sha256":q["layer_sha256"],"unknown":len(q["unknown"]),"excluded":len(q["excluded"]),"labels":[d["rows"][i]["label"] for i in indexes],"filters":list(filters),"displayed_points":len(points),"origin":d["origin"]}}
