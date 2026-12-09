"""Replay research fixtures through public v1 solver API and compare independent oracles."""
import json, tempfile, time, math, unittest, hashlib, platform, resource
from pathlib import Path
import numpy as np
import scipy
from possibly import Store, envelope, canonical, hash_bytes
from possibly.solver import solve, method, _num, save_receipt, load_receipt
from tests.test_solver import SolverTests, pred
from research.navigation.fixture import cases as image_cases, SIGMA
from research.worlds.world import point

def world_replay(t):
    coords=[(3,7),(19,11),(29,27),(10,26),(23,5),(6,17)]
    # Same pinned generator as Step 23. Independent scalar oracle compares all seeds.
    rows=[{"seed":str(s),**{f"h{j}":str(point(s,x,y)) for j,(x,y) in enumerate(coords)}} for s in range(4096)]
    config={"rows":rows};vs={"seed":range(4096),**{f"h{j}":range(101) for j in range(6)}}
    sp=t.setup_space(vs,config,gen="finite-rows-v1")
    result=[]
    for target in (17,41,302,2026,3141,4095):
        truth=[point(target,x,y) for x,y in coords]
        previous=set(range(4096))
        for k in (1,2,4,6,7):
            obs=truth[:k] if k<=6 else [101]+truth[1:]
            ids=[t.observation(sp,f"h{j}",v) for j,v in enumerate(obs)]
            sid=t.snapshot(sp,ids)
            r=solve(t.store,sid,"finite",config)
            oracle=[s for s in range(4096) if all(point(s,*coords[j])==v for j,v in enumerate(obs))]
            found=[int(q["seed"]) for q in r["candidates"]]
            assert r["complete"] and found==oracle and set(found)<=previous
            previous=set(found)
            result.append({"target":target,"constraints":k,"count":len(found),"status":r["status"],"state_id":sid,"receipt_id":save_receipt(Path(t.tmp.name)/"receipts",r)})
    return result

def image_replay(t):
    _,images,queries=image_cases()
    result=[]
    for q in queries:
        # Derived per-candidate feature table, NOT new empirical evidence.
        # The hard mismatch count is computed from the actual observed pixels.
        rows=[]
        for i,a in enumerate(images):
            hard=int(np.count_nonzero(a[q["hard"]]!=q["obs"][q["hard"]]))
            diff=a[q["soft"]].astype(np.float64)-q["soft_obs"][q["soft"]]
            norm=float(np.linalg.norm(diff))
            rows.append({"candidate":str(i),"mismatch":str(hard),"norm":_num(norm)})
        config={"rows":rows}
        sp=t.setup_space({"candidate":range(36),"mismatch":{"kind":"interval","lower":"0","upper":"3072"},"norm":{"kind":"unbounded"}},config,gen="finite-rows-v1",model=True,predicates=[pred("eq",["mismatch"],{"value":"0"})])
        sid=t.snapshot(sp,[t.observation(sp,"norm","0",{"kind":"stddev","sigma":str(int(SIGMA))})])
        r=solve(t.store,sid,"posterior",config)
        found=[int(a["candidate"]) for a in r["candidates"]]
        assert r["complete"] and found==q["valid"]
        error=None;top=None
        if found:
            diff=images[found][:,q["soft"],:].astype(np.float64)-q["soft_obs"][q["soft"]]
            ll=-np.sum(diff*diff,axis=(1,2))/(2*SIGMA**2)
            w=np.exp(ll-ll.max());w/=w.sum()
            got=np.array([float(v) for v in r["posterior"]["weights"]])
            error=float(np.max(np.abs(w-got)))
            assert error<1e-12
            top=found[r["posterior"]["map_index"]]
            assert top==found[int(np.argmax(w))]
        else:assert r["status"]=="inconsistent" and r["posterior"]["weights"] is None
        result.append({"id":q["id"],"stage":q["stage"],"count":len(found),"status":r["status"],"truth_top1":top==q["truth_id"] if found else None,"max_weight_error":error,"state_id":sid,"receipt_id":save_receipt(Path(t.tmp.name)/"receipts",r)})
    return result

def main():
    t0=time.perf_counter()
    suite=unittest.defaultTestLoader.discover("tests")
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped or result.testsRun<80:raise SystemExit(1)
    t=SolverTests();t.setUp()
    try:
        worlds=world_replay(t);images=image_replay(t)
        audit=t.store.audit()
        receipt_dir=Path(t.tmp.name)/"receipts"
        assert len(list(receipt_dir.glob("*.json")))==54
        assert all(load_receipt(receipt_dir,r["receipt_id"])["state_id"]==r["state_id"] for r in worlds+images)
    finally:t.tearDown()
    report={"status":"PASS_SOLVER_API","tests":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),"skips":len(result.skipped),"math_cases":24,"world_cases":len(worlds),"image_cases":len(images),"range_fit_cases":1,"worlds":worlds,"images":images,"image_truth_top1":sum(r["truth_top1"] is True for r in images),"image_contradictions":sum(r["status"]=="inconsistent" for r in images),"max_posterior_weight_error":max(r["max_weight_error"] for r in images if r["max_weight_error"] is not None),"store_audit":audit,"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"elapsed_ms":(time.perf_counter()-t0)*1000,"policy":"bounded offline fixtures, no empirical truth, general solver or production readiness claim"}
    out=Path("out/solver");out.mkdir(parents=True,exist_ok=True)
    (out/"result.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print("SOLVER_RESULT "+json.dumps(report,sort_keys=True),flush=True)
if __name__=="__main__":main()
