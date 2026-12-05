import json,sys
from pathlib import Path
root=Path(sys.argv[1])
ids={"clip","siglip2","vit-logits","deterministic"}
rows=[json.loads(p.read_text()) for p in root.glob("*/result.json")]
assert {r["id"] for r in rows}==ids and len(rows)==4
assert len({r["fixture_manifest_sha256"] for r in rows})==1
assert all(r["query_count"]==36 and r["gallery_count"]==12 and r["status"]=="PASS_EXECUTION" for r in rows)
assert all(0<=r["identity_recall_at_1"]<=r["identity_recall_at_3"]<=1 for r in rows)
# Successful execution is not an accuracy claim: rank against measured task criteria.
rows.sort(key=lambda r:(-r["identity_recall_at_1"],-r["mrr"],r["warm_single_median_ms"]))
result={"status":"PASS_BOUNDED_COMPARISON","results":rows,"best_synthetic_identity":rows[0]["id"],"policy":"no universal winner; exact state constraints override all learned ranking; synthetic benchmark only"}
(root/"comparison.json").write_text(json.dumps(result,indent=2)+"\n")
print("VISUAL_COMPARISON "+json.dumps(result,sort_keys=True))
