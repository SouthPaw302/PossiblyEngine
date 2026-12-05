import json,sys,statistics
from pathlib import Path
from fixture import dump
root=Path(sys.argv[1])
rows=[json.loads(p.read_text()) for p in root.glob("*/result.json")]
assert len(rows)==3
assert {(r["mode"],r["seed"]) for r in rows}=={("exact",0),("diffusion",17),("diffusion",18)}
assert all(r["status"]=="PASS_EXECUTION" for r in rows)
assert len({r["fixture_sha256"] for r in rows})==1
exact=next(r for r in rows if r["mode"]=="exact")
assert [len(r["candidate_ids"]) for r in exact["rows"]]==[1,3,0]
assert all(c["grammar_valid"] and c["known_pixel_violations"]==0 for r in exact["rows"] for c in r["candidates"])
learned=[r for r in rows if r["mode"]=="diffusion"]
for r in learned:
    assert len(r["rows"])==5
    assert len([x for x in r["rows"] if x.get("status")=="REJECTED_UNSAT_IN_GRAMMAR" and x["model_calls"]==0])==1
    assert {(x["case"],x["mode"]) for x in r["rows"] if "mode" in x}=={(c,m) for c in ("unique","ambiguous") for m in ("guided","unconditional")}
summary={}
for mode in ("guided","unconditional"):
    a=[x for r in learned for x in r["rows"] if x.get("mode")==mode]
    assert len(a)==4 and all(x["model_calls"]==32 and x["projected"]["known_pixel_violations"]==0 for x in a)
    summary[mode]={"samples":len(a),"mean_raw_known_mae":statistics.mean(x["raw"]["known_mae"] for x in a),"mean_raw_pixel_violations":statistics.mean(x["raw"]["known_pixel_violations"] for x in a),"mean_projected_known_mae":statistics.mean(x["projected"]["known_mae"] for x in a),"mean_projected_nearest_grammar_mae":statistics.mean(x["projected"]["nearest_admissible_mae"] for x in a),"mean_hidden_truth_mae":statistics.mean(x["projected"]["hidden_truth_mae"] for x in a),"exact_grammar_admissions":sum(x["projected"]["grammar_valid"] for x in a),"median_ms":statistics.median(x["elapsed_ms"] for x in a)}
    assert all(x["disposition"]==("admitted_exact_grammar" if x["projected"]["grammar_valid"] else "unverified_generated_proposal") for x in a)
    summary[mode]["distinct_projected_rasters"]=len({x["projected"]["pixel_sha256"] for x in a})
report={"status":"PASS_BOUNDED_COMPARISON","fixture_sha256":rows[0]["fixture_sha256"],"exact_counts":[1,3,0],"summary":summary,"runs":rows,"policy":"exact finite grammar is authoritative only within its stated domain; diffusion samples are proposals, zero known-pixel error after projection is by construction, not proof of geometry"}
dump(root/"comparison.json",report)
print("GEN_COMPARISON "+json.dumps({k:v for k,v in report.items() if k!="runs"},sort_keys=True),flush=True)
