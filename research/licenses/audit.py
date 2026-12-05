"""Collect complete installed Python distribution metadata and model card license evidence; no weights."""
import json, sys, hashlib, pathlib, importlib.metadata as md, urllib.request, concurrent.futures, re
P=pathlib.Path("audit-output");P.mkdir(exist_ok=True)
def write(name,data):
 (P/name).write_text(json.dumps(data,indent=2)+"\n")
def packages():
 rows=[]
 for d in md.distributions():
  m=d.metadata
  notices=[]
  for f in d.files or []:
   if re.search(r"(^|/)(licenses?/|license[^/]*$|copying[^/]*$|notice[^/]*$|copyright[^/]*$)",str(f),re.I):
    p=d.locate_file(f)
    if p.is_file() and p.stat().st_size<=5_000_000:
     b=p.read_bytes();notices.append({"path":str(f),"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b)})
  rows.append(dict(name=m["Name"],version=d.version,license_expression=m.get("License-Expression"),license=m.get("License","")[:1500],classifiers=[x for x in m.get_all("Classifier",[]) if x.startswith("License")],requires=m.get_all("Requires-Dist",[]),notices=notices))
 rows.sort(key=lambda x:x["name"].lower())
 write("packages.json",rows)
 print("STEP6_PACKAGES="+json.dumps([{k:r[k] for k in ("name","version","license_expression","classifiers")}|{"license":r["license"][:120],"notices":len(r["notices"])} for r in rows],separators=(",",":")))
def get(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PossiblyEngine-license-research/1"}),timeout=30) as r:
  b=r.read(2_000_001)
  if len(b)>2_000_000:raise ValueError("oversize")
  return b
upstreams={"embedding":"sentence-transformers/all-MiniLM-L6-v2","sentiment":"distilbert/distilbert-base-uncased-finetuned-sst-2-english","entities":"dslim/bert-base-NER","generation":"HuggingFaceTB/SmolLM2-135M-Instruct","vision":"google/vit-base-patch16-224","math":"Qwen/Qwen2.5-Math-1.5B-Instruct","coding":"Qwen/Qwen2.5-Coder-0.5B-Instruct","reasoning":"distilbert/distilbert-base-cased-distilled-squad","translation":"Helsinki-NLP/opus-mt-es-en","audio":"openai/whisper-tiny.en"}
def inspect(repo,rev):
 info=json.loads(get(f"https://huggingface.co/api/models/{repo}/revision/{rev}"))
 sha=info["sha"]
 if rev!="main":assert sha==rev
 names=[s["rfilename"] for s in info["siblings"]]
 card=info.get("cardData") or {}
 out={"repo":repo,"revision":sha,"license":card.get("license"),"base_model":card.get("base_model"),"notices":[]}
 for n in names:
  if "/" not in n and (n=="README.md" or re.match(r"^(LICENSE|COPYING|NOTICE)(\.|$)",n,re.I)):
   raw=get(f"https://huggingface.co/{repo}/resolve/{sha}/{n}");txt=raw.decode("utf8",errors="replace")
   if n=="README.md":
    front=txt.split("---",2)[1] if txt.startswith("---") else ""
    match=re.search(r"(?m)^license:\s*([^\n]+)",front)
    if not out["license"] and match:out["license"]=match.group(1).strip()
    out["upstream_reference_present"]=None
    out["card_excerpt_links"]=list(dict.fromkeys(re.findall(r"https://huggingface.co/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",txt)))[:20]
   out["notices"].append({"path":n,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"header":txt[:160] if n!="README.md" else None})
 return out
def model(m):
 try:
  c=inspect(m["repository"],m["revision"]);u=inspect(upstreams[m["role"]],"main")
  linked=upstreams[m["role"]].lower() in " ".join(c.get("card_excerpt_links",[])).lower() or upstreams[m["role"]].lower() in str(c.get("base_model")).lower()
  return {"role":m["role"],"converted":c,"upstream":u,"explicit_upstream_link":linked,"redistribution":"hold_pending_exact_conversion_provenance_and_notices"}
 except Exception as e:return {"role":m["role"],"error":str(e)}
def models():
 ms=json.loads(pathlib.Path("research/models/registry.json").read_text())["models"]
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool: rows=list(pool.map(model,ms))
 write("model-licenses.json",rows)
 for r in rows:print("STEP6_MODEL="+json.dumps(r,separators=(",",":")))
 assert len(rows)==10 and all("error" not in x for x in rows)
if __name__=="__main__":globals()[sys.argv[1]]()
