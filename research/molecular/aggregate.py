import json,sys
from pathlib import Path
from collections import Counter
import numpy as np
root=Path(sys.argv[1])
runs=[json.loads(p.read_text()) for p in root.glob("*/result.json")]
assert len(runs)==3 and {r["source"] for r in runs}=={"pdb-small","pdb-large","pubchem"}
assert all(r["status"]=="PASS_EXECUTION" and r["units"]=="angstrom" for r in runs)
rows=[r for run in runs for r in run["records"]]
assert {str(r["id"]) for r in rows}=={"1CRN","1UBQ","4HHB","702","2244","2519"} and len(rows)==6
for run in runs:
    for r in run["records"]:
        path=root/("molecular-"+run["source"])/(str(r["id"])+"-coordinates.json")
        d=json.loads(path.read_text());x=np.array([a["xyz_A"] for a in d["atoms"]])
        assert d["source_sha256"]==r["receipt"]["sha256"] and d["evidence_class"]==r["evidence_class"]
        assert d["units"]=="angstrom" and x.shape==(r["atom_count"],3) and np.isfinite(x).all()
        assert dict(Counter(a["element"] for a in d["atoms"]))==r["elements"]
        assert np.allclose(x.mean(axis=0),r["centroid_A"],atol=1e-8)
        assert np.allclose(np.ptp(x,axis=0),r["bbox_extent_A"],atol=1e-8)
        assert abs(float(np.sqrt(np.mean(np.sum((x-x.mean(axis=0))**2,axis=1))))-r["radius_of_gyration_unweighted_A"])<1e-8
        g=r["constraint_probe"];assert [g["three_anchor_candidates"],g["four_anchor_candidates"],g["contradictory_candidates"]]==[2,1,0]
        assert g["target_reconstruction_error_A"]<1e-7
        if run["source"]=="pubchem":
            assert d["evidence_class"]=="computational_conformer_proposal" and len(d["bonds"])==r["bonds"]
            for b in d["bonds"]:assert abs(np.linalg.norm(x[b["a"]]-x[b["b"]])-b["length_A"])<1e-8
        else:assert d["evidence_class"]=="experimentally_constrained_deposited_model"
pdb=[r for r in rows if r["source"]=="wwPDB/RCSB"];pc=[r for r in rows if r["source"]=="NIH NCBI PubChem"]
report={"status":"PASS_BOUNDED_MOLECULAR_COMPARISON","pdb_entries":len(pdb),"pdb_atom_site_rows":sum(r["atom_count"] for r in pdb),"pubchem_conformers":len(pc),"pubchem_atoms":sum(r["atom_count"] for r in pc),"pubchem_bonds":sum(r["bonds"] for r in pc),"coordinate_records_verified":sum(r["atom_count"] for r in rows),"max_reconstruction_error_A":max(r["constraint_probe"]["target_reconstruction_error_A"] for r in rows),"constraint_cases_passed":len(rows)*3,"records":rows,"runs":[{"source":r["source"],"peak_rss_kib":r["peak_rss_kib"]} for r in runs],"policy":"PDB deposited models not exact observations; PubChem computed conformers not measured geometry; derived distance probes not independent experimental evidence"}
(root/"comparison.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print("MOLECULAR_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
