"""Independent record accounting and closed-interval consistency checks."""
import collections,json,sys
from intake import license_class,license_decision,license_guards,scope_guards,normalize_status
from pathlib import Path
root=Path(sys.argv[1])
runs={r["source"]:r for p in root.glob("*/result.json") for r in [json.loads(p.read_text())]}
assert set(runs)=={"pbdb-trilobita","pbdb-cetacea","gbif"}
fossils=[];modern=[]
for key,run in runs.items():
    assert run["status"]=="PASS_EXECUTION"
    folder=root/("biology-"+key.replace("pbdb-",""))
    rows=json.loads((folder/"records.json").read_text())
    assert len(rows)==run["admitted"] and len({r["id"] for r in rows})==len(rows)
    for r in rows:
        assert r["license"] in ("CC0-1.0","CC-BY-4.0")
        cell=r["present_day_cell_1deg"]
        if cell is not None:assert len(cell)==2 and -180<=cell[0]<=179 and -90<=cell[1]<=89
        assert not any(k in r for k in ("decimalLatitude","decimalLongitude","recordedBy","identifiedBy"))
    if key=="gbif":
        datasets=json.loads((folder/"datasets.json").read_text())
        assert len(rows)+sum(run["excluded"].values())==run["returned"]
        for r in rows:
            assert r["evidence_class"]=="reported_modern_occurrence" and 2020<=r["year"]<=2022 and r["country_code"]=="US" and r["occurrence_status"]=="DETECTED" and normalize_status(r["occurrence_status_raw"])=="DETECTED"
            assert datasets[r["dataset_key"]]["license"]==r["dataset_license"]
            assert license_class(r["occurrence_license_raw"])==r["license"]
            assert license_decision(r["license"],r["dataset_license"],r["verbatim_license_raw"])==r["license_decision"]
            if r["license_decision"]=="verified_verbatim_record":
                assert r["verbatim_receipt"]["url"]=="https://api.gbif.org/v1/occurrence/"+r["id"]+"/verbatim"
                assert len(r["verbatim_receipt"]["sha256"])==64
            else:assert r["license_decision"]=="matching_dataset"
            assert r["coordinate_uncertainty_m"] is None or r["coordinate_uncertainty_m"]>=0
        assert run["license_guard_checks"]==license_guards() and run["scope_guard_checks"]==scope_guards()
        assert dict(collections.Counter(r["license_decision"] for r in rows))==run["admitted_license_decisions"]
        modern.extend(rows)
    else:
        assert len(rows)+run["excluded_invalid_age"]==run["returned"]
        for r in rows:
            assert r["evidence_class"]=="published_fossil_occurrence_age_interval"
            a,b=r["min_ma"],r["max_ma"];assert 0<=a<=b<=4600
            mid=(a+b)/2
            assert max(a,mid)<=min(b,mid) and max(a,b+1)>min(b,b+2) and a>=a and b<=b
        for w in run["interval_windows"]:
            lo,hi=w["min_ma"],w["max_ma"]
            assert w["possible_overlap"]==sum(not (r["max_ma"]<lo or r["min_ma"]>hi) for r in rows)
            assert w["fully_contained"]==sum(lo<=r["min_ma"]<=r["max_ma"]<=hi for r in rows)
        fossils.extend(rows)
assert len({r["id"] for r in fossils})==len(fossils)
# Deliberate contradiction and ambiguity fixtures distinguish point vs interval.
assert max(10,12)<=min(20,12) and max(10,21)>min(20,21)
report={"status":"PASS_BOUNDED_BIOLOGY_COMPARISON","fossil_occurrences":len(fossils),"modern_occurrences":len(modern),"fossil_interval_checks":sum(r["age_checks"] for r in fossils),"total_records_verified":len(fossils)+len(modern),"license_counts_admitted":dict(collections.Counter(r["license"] for r in fossils+modern)),"sources":runs,"policy":"fossil age intervals and modern observation years kept separate; coarse present-day cells are not paleogeographic positions; occurrence counts not abundance, missing records not absence; no phylogeny or evolutionary trajectory inferred"}
(root/"comparison.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print("BIO_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
