"""Portable deterministic CI receipt; no network, models, or external packages."""
import hashlib,json,platform,sqlite3,tempfile,time,unittest
from pathlib import Path
from possibly import Store,RenderReader,migrate_v0,canonical,identity
from tests.test_contract import legacy,T
def main():
    started=time.perf_counter()
    suite=unittest.defaultTestLoader.discover("tests",pattern="test_contract.py")
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped or result.testsRun<48:
        raise SystemExit(1)
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/"state.sqlite"
        rows,sid=migrate_v0(legacy(),retrieved_utc=T)
        with Store(path) as store:
            ids=store.append_many(rows)
            audit=store.audit()
            payload=canonical(store.get(sid))
            assert sid==identity(store.get(sid))
        reader=RenderReader(path)
        try:
            snapshot=reader.snapshot(sid)
            assert canonical(snapshot["state"])==payload
        finally:
            reader.close()
    out=Path("out/contract");out.mkdir(parents=True,exist_ok=True)
    (out/"state.json").write_bytes(payload)
    (out/"records.json").write_bytes(canonical(rows))
    receipt={"status":"PASS_STATE_EVIDENCE_CONTRACT","tests":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),"skips":len(result.skipped),"migration_records":len(rows),"migration_state_id":sid,"migration_record_ids_sha256":hashlib.sha256(canonical(ids)).hexdigest(),"store_audit":audit,"python":platform.python_version(),"sqlite":sqlite3.sqlite_version,"elapsed_ms":(time.perf_counter()-started)*1000,"policy":"offline reference contract, not scientific certification or adversarial local filesystem security"}
    (out/"result.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print("CONTRACT_RESULT "+json.dumps(receipt,sort_keys=True),flush=True)
if __name__=="__main__":
    main()
