import hashlib,json,tempfile
from pathlib import Path
from possibly import Store,canonical,parse,identity
root=Path("out/contract-compare")
a,b=[root/("contract-"+v) for v in ("3.12","3.13")]
receipts=[json.loads((d/"result.json").read_text()) for d in (a,b)]
assert all(r["status"]=="PASS_STATE_EVIDENCE_CONTRACT" and r["tests"]>=48 and r["failures"]==r["errors"]==r["skips"]==0 for r in receipts)
for name in ("state.json","records.json"):
    assert (a/name).read_bytes()==(b/name).read_bytes()
rows=parse((a/"records.json").read_bytes())
with tempfile.TemporaryDirectory() as td:
    with Store(Path(td)/"replay.sqlite") as store:
        ids=store.append_many(rows)
        state_id=ids[-1]
        assert state_id==receipts[0]["migration_state_id"]==receipts[1]["migration_state_id"]
        assert canonical(store.get(state_id))==(a/"state.json").read_bytes()
        audit=store.audit()
        assert all(r["store_audit"]==audit for r in receipts)
report={"status":"PASS_CONTRACT_CROSS_VERSION","receipts":receipts,"byte_identical_state":True,"byte_identical_records":True,"independent_replay":audit,"state_id":state_id,"records_sha256":hashlib.sha256((a/"records.json").read_bytes()).hexdigest()}
(root/"comparison.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print("CONTRACT_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
