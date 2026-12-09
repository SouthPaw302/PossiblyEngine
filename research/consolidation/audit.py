"""Offline consistency check for the Step 24 frozen evidence ledger, not rerun experiments."""
import json,subprocess,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[2]
folder=Path(__file__).parent
d=json.loads((folder/"index.json").read_text())
def git(*args):return subprocess.check_output(["git",*args],cwd=root).decode().strip()
def require(ok,msg):
    if not ok:raise ValueError(msg)
steps=d["steps"];runs={r["id"]:r for r in d["runs"]}
require([s["step"] for s in steps]==list(range(1,24)),"step sequence")
require(len(runs)==len(d["runs"])==22,"run receipt count")
require(sum(r["conclusion"]=="success" for r in runs.values())==20,"successful run count")
require(sum(r["conclusion"]=="failure" for r in runs.values())==2,"failed run count")
require([s["step"] for s in steps if s["status"]=="deferred"]==[9],"deferred scope")
require(all(s["status"]=="verified_bounded" for s in steps if s["step"]!=9),"research disposition")
require(all(r["status"]=="completed" for r in runs.values()),"incomplete historical receipt")
subprocess.run(["git","merge-base","--is-ancestor",d["baseline_commit"],"HEAD"],cwd=root,check=True)
checks=0
for s in steps:
    require(s["limits"] and s["evidence"],"missing scope")
    require(s["run_ids"] or s["step"] in (1,4),"missing run receipt")
    for rid in s["run_ids"]:
        r=runs[rid]
        require(r["conclusion"]==("failure" if s["step"]==9 else "success"),"incorrect success promotion")
        require(git("cat-file","-t",r["head_sha"])=="commit","invalid run commit")
    for e in s["evidence"]:
        expected=e["git_blob_sha1"];path=e["path"]
        require(git("rev-parse",d["baseline_commit"]+":"+path)==expected,"baseline blob mismatch "+path)
        require(git("hash-object",path)==expected,"working evidence differs "+path)
        checks+=1
architecture=(folder/"ARCHITECTURE.md").read_text()
require(all(f"**{i} —" in architecture for i in range(25,30)),"implementation gate missing")
road=(root/"research/ROADMAP.md").read_text()
require("| 9 | Gaia data and Gaia Sky interchange | DEFERRED" in road,"Gaia restarted")
require(all(f"| {i} |" in road for i in range(1,30)),"roadmap incomplete")
r={"status":"PASS_RESEARCH_CONSOLIDATION_AUDIT","baseline_commit":d["baseline_commit"],"steps_verified_bounded":22,"steps_deferred":1,"run_receipts":22,"successful_run_receipts":20,"failed_run_receipts":2,"evidence_blob_checks":checks,"unique_evidence_paths":len({e["path"] for s in steps for e in s["evidence"]}),"index_sha256":hashlib.sha256((folder/"index.json").read_bytes()).hexdigest(),"architecture_sha256":hashlib.sha256((folder/"ARCHITECTURE.md").read_bytes()).hexdigest(),"policy":"Offline consistency of frozen receipts and evidence paths; not independent experiment rerun, production clearance or exhaustive historical workflow census."}
(folder/"audit-result.json").write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
print("CONSOLIDATION_RESULT "+json.dumps(r,sort_keys=True))
