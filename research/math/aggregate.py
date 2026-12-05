import json,sys,statistics
from pathlib import Path
from fixture import cases,fixture_hash
root=Path(sys.argv[1]);rows=[json.loads(p.read_text()) for p in root.glob("*/result.json")]
assert len(rows)==9
assert {(r["role"],r["shard"]) for r in rows}=={("exact",0)}|{(role,i) for role in ("math","coding") for i in range(4)}
assert all(r["max_new"]==512 for r in rows)
truth={r["id"]:r for r in cases()}
assert all(r["fixture_sha256"]==fixture_hash(cases()) and r["status"]=="PASS_EXECUTION" for r in rows)
result={}
for role in ("exact","math","coding"):
    jobs=[r for r in rows if r["role"]==role];records=[v for j in jobs for v in j["records"]]
    assert len(records)==len(truth) and {r["id"] for r in records}==set(truth)
    assert all(r["expected"]==truth[r["id"]]["truth"] and r["correct"]==(r["parsed"]==r["expected"]) for r in records)
    groups={g:{"correct":sum(r["correct"] for r in records if r["group"]==g),"count":sum(r["group"]==g for r in records)} for g in sorted({r["group"] for r in records})}
    result[role]={"correct":sum(r["correct"] for r in records),"cases":len(records),"groups":groups,"parse_failures":sum(r["parsed"] is None for r in records),"budget_exhausted":sum(not r["eos"] for r in records),"median_ms":statistics.median(r["elapsed_ms"] for r in records),"peak_rss_kib":max(j["peak_rss_kib"] for j in jobs),"generated_tokens":sum(r["generated_tokens"] for r in records),"records":records}
assert result["exact"]["correct"]==len(truth)
report={"status":"PASS_BOUNDED_COMPARISON","max_new":512,"fixture_sha256":fixture_hash(cases()),"results":result,"policy":"exact typed constraints authoritative; model answer is a proposal only; no broad mathematical reasoning claim"}
(root/"comparison.json").write_text(json.dumps(report,indent=2)+"\n")
print("MATH_COMPARISON "+json.dumps({**report,"results":{k:{a:b for a,b in v.items() if a!="records"} for k,v in result.items()}},sort_keys=True),flush=True)
