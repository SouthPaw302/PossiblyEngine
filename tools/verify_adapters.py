"""End-to-end adapter verification against archived qualified data."""
import json,sys,tempfile
from pathlib import Path
from possibly import Store,ContractError,canonical
from possibly.catalogue import load_layer,query,search,selection,packet
from possibly.contract import hash_bytes,check
from possibly.solver import load_receipt

def reject(fn):
    try:fn()
    except ContractError:return
    raise AssertionError("expected rejection")

def main(directory,out):
    m=json.loads((directory/"manifest.json").read_text())
    records=[]
    with Store(out/"adapter-test.sqlite") as store:
        for item in m["layers"]:
            key=item["key"];d=load_layer(directory,key)
            q=search(store,d)
            assert q["matches"]==list(range(len(d["rows"]))) and not q["unknown"]
            column=next(iter(d["columns"]))
            candidate=next((r["values"][column] for r in d["rows"] if r["values"][column] is not None),None)
            if candidate is not None:
                f={"column":column,"op":"eq","value":candidate,"unit":d["columns"][column]}
                got=search(store,d,[f])
                assert got["matches"]==[i for i,r in enumerate(d["rows"]) if r["values"][column]==candidate]
                assert got["unknown"]==[i for i,r in enumerate(d["rows"]) if r["values"][column] is None]
                reject(lambda:query(d,[{**f,"unit":"bad"}]))
                assert load_receipt(out/"solver-receipts",got["receipt_id"])==got["solver"]
            sid=selection(store,d,0)
            s=store.get(sid)
            for rid in s["body"]["evidence_ids"]:
                e=store.get(rid)["body"];v=d["rows"][0]["values"][e["variable"]]
                assert e["value"]==v and e["class"]==("unknown" if v is None else d["evidence_class"])
                if d["origin"]=="computed" and v is not None:assert e["class"]=="proposal"
            assert selection(store,d,0)==sid
            records.append({"key":key,"rows":len(d["rows"]),"sha256":item["sha256"],"origin":d["origin"],"null_values":sum(v is None for r in d["rows"] for v in r["values"].values()),"selection_id":sid})
        assert len(records)==19
        by={r["key"]:r for r in records}
        assert by["hyg"]["rows"]==1900 and by["srtm"]["rows"]==by["copernicus"]["rows"]==1681
        assert sum(r["rows"] for r in records if r["key"].startswith(("pdb-","pubchem-")))==5820
        assert by["gbif"]["rows"]==14 and by["gbif"]["null_values"]==2
        assert by["pbdb-cetacea"]["rows"]==by["pbdb-trilobita"]["rows"]==100
        assert by["coco"]["rows"]==12 and by["worlds"]["rows"]==12
        assert sum(r["rows"] for r in records if r["key"].startswith("mesh-"))==2
        assert "EGM96" in load_layer(directory,"srtm")["frame"] and "EGM2008" in load_layer(directory,"copernicus")["frame"]
        d=load_layer(directory,"gbif")
        f={"column":"uncertainty","op":"ge","value":"0","unit":"m"}
        q=search(store,d,[f]);assert len(q["unknown"])==2 and len(q["matches"])==12
        # Unknown measurements cannot be coerced into zero or definite absence.
        unknown_index=q["unknown"][0];sid=selection(store,d,unknown_index)
        vals=[store.get(i)["body"] for i in store.get(sid)["body"]["evidence_ids"]]
        assert any(e["class"]=="unknown" and e["value"] is None for e in vals)
        reject(lambda:load_layer(directory,"gaia"));reject(lambda:load_layer(directory,"shapenet"));reject(lambda:load_layer(directory,"../gbif"))
        reject(lambda:load_layer(directory/"missing","hyg"))
        raw=(directory/"hyg.json").read_bytes()
        try:
            (directory/"hyg.json").write_bytes(raw+b" ")
            reject(lambda:load_layer(directory,"hyg"))
        finally:(directory/"hyg.json").write_bytes(raw)
        h=load_layer(directory,"hyg");a=packet(store,h)
        assert len(a["solver"]["candidates"])==1900 and len(a["geometry"]["points"])==256
        b=packet(store,h,1);assert a["state_id"]==b["state_id"] and a["selected_state_id"]!=b["selected_state_id"]
        audit=store.audit()
    r={"status":"PASS_DOMAIN_ADAPTERS","layers":len(records),"rows":sum(r["rows"] for r in records),"records":records,"database_audit":audit,"guard_checks":{"missing_and_held_sources":4,"changed_content":1,"units":len(records),"nulls":2,"coordinate_datums":2,"computed_proposals":3},"policy":"bounded archived catalogues, NASA live bounded intake, source-specific rights; no global or physical-world inference claim"}
    (out/"adapter-result.json").write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
    print("ADAPTER_RESULT "+json.dumps(r,sort_keys=True),flush=True)
if __name__=="__main__":
    directory,out=map(Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True);main(directory,out)
