"""Verify packaged native execution, immutable receipt and failure behavior."""
import hashlib,json,sys,time,subprocess,sqlite3,tempfile
from pathlib import Path
from PIL import Image
from possibly import Store,ContractError,envelope,identity
from possibly.solver import method,load_receipt
from possibly.catalogue import load_layer
from possibly.navigator import snapshot
from possibly.contract import canonical

def reject(fn):
    try:fn()
    except (ContractError,FileNotFoundError):return
    raise AssertionError("expected fail-closed result")

def main(out):
    interaction=json.loads((out/"interaction.json").read_text())
    assert interaction["status"]=="PASS_NATIVE_NAVIGATOR" and not interaction["errors"]
    captures=[]
    for name in ("terrain","contradiction","stellar","unique"):
        p=out/(name+".png");im=Image.open(p).convert("RGB")
        assert im.size==(1440,900) and len(im.getcolors(im.width*im.height))>100
        captures.append({"name":name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"width":im.width,"height":im.height})
    assert len({r["sha256"] for r in captures})==4
    with Store(out/"navigator.sqlite") as s:
        root=interaction["terrain_root"];before=canonical(s.get(root));ev=s.ids("evidence")
        baseline=s.audit();assert baseline["kinds"]["state"]==5 and baseline["kinds"]["evidence"]==3
        config={"projection":"orthographic","orbit_deg":"40","camera_size":"39","resolution":[1440,900],"scope":"initial synthetic terrain native GUI capture"}
        renderer=method("godot-native",config,version="4.4.1")
        receipt=envelope("render",{"state_id":root,"renderer":renderer,"config_sha256":renderer["config_sha256"],"artifact_sha256":captures[0]["sha256"],"media_type":"image/png","created_utc":"2026-12-09T00:00:00Z","purpose":"candidate_visualization"})
        rid=s.append_render(receipt)
        assert s.append_render(receipt)==rid and canonical(s.get(root))==before and s.ids("evidence")==ev
        reject(lambda:s.append(receipt));reject(lambda:s.append_render(s.get(root)))
        reject(lambda:load_layer(out/"unavailable-catalogue","hyg"))
        reject(lambda:snapshot(s,"stellar",root))
        bad=receipt.copy();bad["body"]={**receipt["body"],"artifact_sha256":"invalid"}
        reject(lambda:s.append_render(bad))
        final=s.audit();assert final["records"]==baseline["records"]+1
        for p in (out/"solver-receipts").glob("*.json"):
            r=load_receipt(out/"solver-receipts","sha256:"+p.stem)
            assert s.get(r["state_id"])["kind"]=="state"
    timing=(out/"native-resource.txt").read_text()
    rss=int(next(l.split(":")[-1].strip() for l in timing.splitlines() if "Maximum resident set size" in l))
    assert rss<2_000_000,"native RSS budget exceeded"
    result={"status":"PASS_PACKAGED_NATIVE_E2E","captures":captures,"database_audit_before":baseline,"database_audit_after":final,"render_receipt_id":rid,"state_unchanged":True,"negative_checks":5,"native_peak_rss_kib":rss,"native_rss_cap_kib":2000000,"process_wall_cap_seconds":90,"scope":"Linux software-rendered local source candidate only; no deployment, real-data bundling or production clearance"}
    (out/"release-native-result.json").write_text(json.dumps(result,indent=2)+"\n")
    print("RELEASE_NATIVE_RESULT "+json.dumps(result),flush=True)
if __name__=="__main__":main(Path(sys.argv[1]))
