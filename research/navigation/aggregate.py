"""Audit stored rows, compare accuracy, uncertainty and failure behavior."""
import json,sys,statistics as st
from pathlib import Path
import numpy as np
from research.navigation.fixture import cases,manifest
from research.navigation.benchmark import posterior
root=Path(sys.argv[1]);runs=[json.loads(p.read_text()) for p in root.glob("*/result.json")]
assert len(runs)==2 and {r["model"] for r in runs}=={"clip","siglip2"}
states,images,fixtures=cases();_,key=manifest(states,images,fixtures);by_id={r["id"]:r for r in fixtures}
summary={}
for run in runs:
    assert run["status"]=="PASS_EXECUTION" and run["fixture_sha256"]==key and run["adversarial_guard_checks"]==2 and run["k"]==8
    rows=run["rows"];assert len(rows)==24 and {r["id"] for r in rows}==set(by_id)
    for r in rows:
        f=by_id[r["id"]];e,n,h=r["exact"],r["neural"],r["hybrid"];ids=f["valid"]
        assert r["valid_ids"]==ids and r["truth_id"]==f["truth_id"] and r["stage"]==f["stage"]
        assert np.allclose(e["posterior"],posterior(images,f,ids),atol=1e-10)
        assert set(h["valid_ids"]).issubset(ids)
        assert sorted(n["ranking"])==list(range(36))
        assert n["valid_top1"]==(n["top"] in ids)
        assert n["status"]=="UNVERIFIED_RANKING"
        assert (h["status"]=="UNSAT_CERTIFIED")== (not ids)
        assert h["status"]!="COMPLETE_ENUMERATION" or set(h["valid_ids"])==set(ids)
        assert h["status"]!="PARTIAL_VERIFIED" or h["inspected"]==8
        assert np.allclose(h["conditional_posterior"],posterior(images,f,h["valid_ids"]),atol=1e-10)
        if ids:
            assert abs(h["global_posterior_mass_covered"]-sum(e["posterior"][i] for i in h["valid_ids"]))<1e-8
    sat=[r for r in rows if r["valid_ids"]];unsat=[r for r in rows if not r["valid_ids"]];amb=[r for r in sat if len(r["valid_ids"])>1]
    unique=[r for r in sat if len(r["valid_ids"])==1]
    s={"queries":len(rows),"satisfiable":len(sat),"contradictory":len(unsat),"unique":len(unique),"ambiguous":len(amb),"exact_truth_top1":sum(r["exact"]["truth_top1"] for r in sat),"exact_certified_contradictions":sum(r["exact"]["status"]=="UNSAT_CERTIFIED" for r in unsat),"neural_valid_top1":sum(r["neural"]["valid_top1"] for r in sat),"neural_truth_top1":sum(r["neural"]["truth_top1"] for r in sat),"neural_invalid_top1_all":sum(not r["neural"]["valid_top1"] for r in rows),"neural_contradiction_proposals":len(unsat),"hybrid_truth_top1":sum(r["hybrid"]["truth_top1"] for r in sat),"hybrid_false_admissions":sum(len(set(r["hybrid"]["valid_ids"])-set(r["valid_ids"])) for r in rows),"hybrid_certified_contradictions":sum(r["hybrid"]["status"]=="UNSAT_CERTIFIED" for r in unsat),"hybrid_fallbacks":sum(r["hybrid"]["fallback"] for r in rows),"hybrid_partial_results":sum(r["hybrid"]["status"]=="PARTIAL_VERIFIED" for r in rows),"hybrid_ambiguous_singleton_partial":sum(r["hybrid"]["status"]=="PARTIAL_VERIFIED" and len(r["hybrid"]["valid_ids"])==1 for r in amb),"hybrid_mean_admissible_recall":st.mean(r["hybrid"]["admissible_recall"] for r in sat),"hybrid_mean_posterior_mass":st.mean(r["hybrid"]["global_posterior_mass_covered"] for r in sat),"hybrid_min_posterior_mass":min(r["hybrid"]["global_posterior_mass_covered"] for r in sat),"hybrid_mean_total_variation":st.mean(r["hybrid"]["total_variation_from_full"] for r in sat),"exact_mean_entropy_ambiguous_bits":st.mean(r["exact"]["entropy_bits"] for r in amb),"exact_median_ms":st.median(r["exact"]["elapsed_ms"] for r in rows),"neural_median_ms":st.median(r["neural"]["elapsed_ms"] for r in rows),"hybrid_median_ms":st.median(r["hybrid"]["end_to_end_ms"] for r in rows),"hybrid_mean_inspected":st.mean(r["hybrid"]["inspected"] for r in rows),"gallery_index_ms":run["index_ms"],"model_peak_rss_kib":run["peak_rss_kib"],"adversarial_guard_checks":run["adversarial_guard_checks"]}
    s["by_stage"]=[{"stage":i,"queries":len(g),"valid_states":sorted({len(r["valid_ids"]) for r in g}),"neural_valid_top1":sum(r["neural"]["valid_top1"] for r in g),"hybrid_fallbacks":sum(r["hybrid"]["fallback"] for r in g)} for i in range(4) for g in [[r for r in rows if r["stage"]==i]]]
    summary[run["model"]]=s
# Compare exact-only process RSS, not RSS polluted by loaded neural model.
baseline=json.loads((root/"navigation-exact"/"baseline.json").read_text())
assert baseline["fixture_sha256"]==key and baseline["queries"]==24 and baseline["certified_contradictions"]==6
report={"status":"PASS_BOUNDED_NAVIGATION_COMPARISON","fixture_sha256":key,"summary":summary,"exact_only":baseline,"policy":"exact posterior conditional on stated finite uniform prior and noise model; neural similarities uncalibrated; hybrid conditional subset only, never global uniqueness unless exhaustively checked"}
(root/"comparison.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print("NAV_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
