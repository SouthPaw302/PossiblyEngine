"""Step 3: inspect exact Hub revisions, LFS metadata, card declarations and small supporting files.
No ONNX weight bytes are downloaded here. Remote LFS digest agreement is not byte-level local inference proof.
"""
import concurrent.futures as cf, hashlib, json, re, time, urllib.request, urllib.parse
from pathlib import Path
HERE=Path(__file__).parent
models=json.loads((HERE/"registry.json").read_text())["models"]
HEX=re.compile(r"^[a-f0-9]{64}$")
def fetch(url,limit=20_000_000):
 for attempt in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PossiblyEngine-model-audit/1"}),timeout=25) as r:
    b=r.read(limit+1)
   if len(b)>limit:raise ValueError("response exceeds limit")
   return b
  except Exception:
   if attempt==2:raise
   time.sleep(attempt+1)
def audit(m):
 repo,rev=m["repository"],m["revision"];base=f"https://huggingface.co/{repo}/resolve/{rev}/"
 api=f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"
 info=json.loads(fetch(api));assert info["sha"]==rev,(repo,"revision mismatch")
 siblings={s["rfilename"]:s for s in info["siblings"]}
 weights=[];supports=[];issues=[]
 for name,expected in m["artifacts"].items():
  assert HEX.fullmatch(expected["sha256"]) and expected["bytes"]>0
  s=siblings.get(name)
  if not s:issues.append("missing inherited artifact: "+name);continue
  if name.endswith(".onnx"):
   lfs=s.get("lfs") or {}
   digest=lfs.get("sha256")
   status="matched_remote_lfs_metadata" if digest==expected["sha256"] and s.get("size")==expected["bytes"] else "mismatch_or_unavailable"
   if status!="matched_remote_lfs_metadata":issues.append("weight metadata mismatch: "+name)
   weights.append({"path":name,"expected_sha256":expected["sha256"],"remote_sha256":digest,"expected_bytes":expected["bytes"],"remote_bytes":s.get("size"),"status":status})
 # Lock all small common runtime support files, including inherited expanded artifacts.
 selected={n for n in siblings if "/" not in n and (n.endswith((".json",".txt",".spm",".model",".tiktoken")) or n=="merges.txt") and n not in ("README.md","LICENSE","NOTICE")}
 selected.update(n for n in m["artifacts"] if not n.endswith(".onnx"))
 for name in sorted(selected):
  s=siblings.get(name)
  if not s:continue
  if s.get("size",0)>20_000_000:
   issues.append("oversize support: "+name);continue
  raw=fetch(base+urllib.parse.quote(name,safe="/"))
  sha=hashlib.sha256(raw).hexdigest()
  gitsha=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
  expected=m["artifacts"].get(name)
  if expected and (sha!=expected["sha256"] or len(raw)!=expected["bytes"]):issues.append("support mismatch: "+name)
  if s.get("lfs"):
   if sha!=s["lfs"].get("sha256"):issues.append("support LFS mismatch: "+name)
  elif s.get("blobId") and gitsha!=s["blobId"]:issues.append("support git mismatch: "+name)
  supports.append({"path":name,"sha256":sha,"bytes":len(raw),"git_blob_sha1":gitsha,"inherited":bool(expected)})
 card=info.get("cardData") or {};license_value=card.get("license");card_hash=None
 if "README.md" in siblings:
  raw=fetch(base+"README.md",2_000_000);card_hash=hashlib.sha256(raw).hexdigest()
  if not license_value:
   match=re.search(r"(?m)^license:\s*([^\n]+)",raw.decode("utf-8",errors="replace").split("---",2)[1] if raw.startswith(b"---") else "")
   if match:license_value=match.group(1).strip()
 # A missing card license must block redistribution, not be inferred from family name.
 return {"role":m["role"],"repository":repo,"revision":rev,"dtype":m["dtype"],"license_card_declaration":license_value,"license_status":"declared_review_required" if license_value else "missing_declaration_hold","card_sha256":card_hash,"card_url":f"https://huggingface.co/{repo}/blob/{rev}/README.md","weight_metadata":weights,"support_locks":supports,"issues":issues,"runtime_status":"verified_bounded_cpu_smoke_step14" if m["role"]=="embedding" else "not_tested_in_PossiblyEngine"}
def safe(m):
 try:return audit(m)
 except Exception as e:return {"role":m["role"],"repository":m["repository"],"revision":m["revision"],"error":str(e),"issues":["audit_failed"],"weight_metadata":[],"support_locks":[]}
with cf.ThreadPoolExecutor(max_workers=5) as pool: rows=list(pool.map(safe,models))
summary={"models":len(rows),"revisions_resolved":sum("error" not in r for r in rows),"remote_weight_matches":sum(w["status"]=="matched_remote_lfs_metadata" for r in rows for w in r["weight_metadata"]),"expected_weight_files":sum(n.endswith(".onnx") for m in models for n in m["artifacts"]),"support_files_hashed":sum(len(r["support_locks"]) for r in rows),"license_declarations":sum(bool(r.get("license_card_declaration")) for r in rows),"issues":sum(len(r["issues"]) for r in rows)}
out={"schema":"possibly.model-lock-audit.v1","summary":summary,"models":rows,"scope":"remote LFS metadata; actual support bytes; no new weight downloads or full runtime proof; license declarations not legal clearance"}
Path("out").mkdir(exist_ok=True);Path("out/model-lock-audit.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps(summary))
for r in rows:print(json.dumps({k:r.get(k) for k in ("role","repository","revision","license_card_declaration","issues","error")} ))
if summary["issues"] or summary["revisions_resolved"]!=len(models) or summary["remote_weight_matches"]!=summary["expected_weight_files"]:raise SystemExit(1)
