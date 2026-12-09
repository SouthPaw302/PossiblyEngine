"""Inspect native graphical captures and persistent state after GUI interaction."""
import json,hashlib
from pathlib import Path
from PIL import Image
from possibly import Store
from possibly.solver import load_receipt

out=Path("out/navigator")
r=json.loads((out/"interaction.json").read_text())
assert r["status"]=="PASS_NATIVE_NAVIGATOR" and not r["errors"]
assert r["final_state"]==r["terrain_child"]!=r["terrain_root"]
captures=[]
for name in ("terrain","contradiction","stellar","unique"):
    p=out/(name+".png")
    im=Image.open(p).convert("RGB")
    assert im.width>=1200 and im.height>=700
    colors=im.getcolors(im.width*im.height)
    assert len(colors)>100
    captures.append({"name":name,"width":im.width,"height":im.height,"colors":len(colors),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
assert len({c["sha256"] for c in captures})==4
with Store(out/"navigator.sqlite",readonly=True) as s:
    audit=s.audit()
    assert audit["kinds"]["state"]==5 and audit["kinds"]["evidence"]==3
    assert len(s.get(r["terrain_root"])["body"]["evidence_ids"])==0
    assert len(s.get(r["terrain_child"])["body"]["evidence_ids"])==1
    assert s.get(r["terrain_child"])["body"]["parent_id"]==r["terrain_root"]
    for p in (out/"solver-receipts").glob("*.json"):
        receipt=load_receipt(out/"solver-receipts","sha256:"+p.stem)
        assert s.get(receipt["state_id"])["kind"]=="state"
report={"status":"PASS_NATIVE_NAVIGATOR","interaction":r,"captures":captures,"database_audit":audit,"solver_receipts":len(list((out/"solver-receipts").glob("*.json"))),"policy":"native synthetic interaction smoke, not empirical astronomy, physical time propagation, browser or production release"}
(out/"result.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print("NAVIGATOR_RESULT "+json.dumps(report,sort_keys=True),flush=True)
