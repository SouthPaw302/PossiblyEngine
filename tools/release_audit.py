"""Fresh OSV advisory query for the exact installed Python environment.
No vulnerability-free guarantee. Unavailable or findings => release hold."""
import json,sys,urllib.request,importlib.metadata as im,hashlib
from pathlib import Path
from datetime import datetime,timezone
out=Path("out/release-audit");out.mkdir(parents=True,exist_ok=True)
rows=[]
for d in im.distributions():
    name=d.metadata.get("Name")
    if not name:continue
    notices=[]
    for f in d.files or []:
        if any(x in str(f).lower().split("/")[-1] for x in ("license","notice","copyright")):
            p=d.locate_file(f)
            if p.is_file():notices.append({"path":str(f),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
    rows.append({"name":name,"version":d.version,"license":d.metadata.get("License-Expression") or d.metadata.get("License"),"license_classifiers":[c for c in d.metadata.get_all("Classifier",[]) if c.startswith("License")],"notice_files":notices})
rows.sort(key=lambda r:r["name"].lower())
queries=[{"package":{"ecosystem":"PyPI","name":r["name"]},"version":r["version"]} for r in rows]
report={"packages":rows,"query_count":len(queries),"retrieved_utc":datetime.now(timezone.utc).isoformat(),"findings":[],"status":"HOLD_ADVISORY_UNAVAILABLE","release_holds":["project license unselected","native and OS dependency notice/security review not complete","no public deployment approval","third-party data and weight redistribution not cleared"]}
try:
    req=urllib.request.Request("https://api.osv.dev/v1/querybatch",data=json.dumps({"queries":queries}).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=40) as f:raw=f.read(2_000_001)
    assert len(raw)<=2_000_000
    result=json.loads(raw)["results"];assert len(result)==len(rows)
    assert all(not r.get("next_page_token") for r in result),"paginated advisory result cannot be treated as complete"
    for pkg,r in zip(rows,result):
        for v in r.get("vulns",[]):report["findings"].append({"package":pkg["name"],"version":pkg["version"],"id":v["id"]})
    report["status"]="HOLD_ADVISORY_FINDINGS" if report["findings"] else "PASS_SCOPED_PYTHON_ADVISORY_SCAN"
    report["response_sha256"]=hashlib.sha256(raw).hexdigest()
except Exception as exc:
    report["error_type"]=type(exc).__name__
(out/"audit-result.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print("RELEASE_AUDIT "+json.dumps({k:v for k,v in report.items() if k!="packages"}),flush=True)
if report["status"]!="PASS_SCOPED_PYTHON_ADVISORY_SCAN":sys.exit(1)
