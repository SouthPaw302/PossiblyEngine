"""Use the existing NeuralMesh cabin, not a competing orchestration stack."""
import json,os,uuid
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.parse import urlencode,urlsplit
from .guide import retrieve

CABIN_URL="https://neuralmesh-ten.vercel.app/api/mesh"

def credentials():
    token=os.environ.get("POSSIBLY_MESH_TOKEN") or os.environ.get("NEURALMESH_ACCESS_TOKEN")
    endpoint=os.environ.get("POSSIBLY_MESH_URL") or os.environ.get("NEURALMESH_URL") or CABIN_URL
    return endpoint.rstrip("/"),token

def configured():
    return bool(credentials()[1])

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def call(query="",payload=None):
    endpoint,token=credentials()
    if not token:raise ValueError("NeuralMesh owner access is not configured")
    p=urlsplit(endpoint)
    if p.username or p.password or p.query or p.fragment or not p.hostname or (p.scheme!="https" and not (p.scheme=="http" and p.hostname in ("127.0.0.1","::1","localhost"))):
        raise ValueError("Invalid mesh endpoint")
    if query and not query.startswith("?"):raise ValueError("Invalid mesh query")
    headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}
    with build_opener(NoRedirect()).open(Request(endpoint+query,data=None if payload is None else json.dumps(payload).encode(),headers=headers),timeout=20) as r:
        return json.loads(r.read(2_000_000))

def health():
    if not configured():return {"status":"not-configured"}
    response=call("?health=1")
    if response.get("status")!="configured" or response.get("mode")!="research" or not response.get("workflow"):
        raise ValueError("Unexpected NeuralMesh health response")
    return {k:response.get(k) for k in ("status","mode","workflow","ref","commit")}

def submit(question,state,history):
    refs=retrieve(question,state["domain"])
    context=json.dumps({"mission":state["title"],"remaining":state["count"],"clues":state["clues"],"research":[{"path":x["source"],"summary":x["summary"]} for x in refs]},ensure_ascii=True)
    result=call(payload={"clientRequestId":str(uuid.uuid4()),"message":question[:1500],"mode":"auto","context":context[:4000],"history":[{"role":x["role"],"content":x["content"][:1000]} for x in history[-3:]],"memory":[],"feedback":[],"recordExperience":False})
    return {"mode":"mesh","request_id":result["id"],"sources":[x["source"] for x in refs]}

def status(request_id):
    uuid.UUID(request_id)
    result=call("?"+urlencode({"id":request_id,"activity":"1","skipPreview":"1"}))
    if result.get("status") in ("queued","in_progress","awaiting-run","submitted","result-pending","requested","waiting","pending") and "answer" not in result:
        return {"mode":"mesh","request_id":request_id,"activity":result.get("activity"),"run_id":result.get("runId"),"status":result.get("status")}
    if result.get("status")!="completed" or result.get("conclusion")!="success":raise ValueError("Mesh run has not successfully completed")
    a=result.get("answer")
    if not a or a.get("error") or a.get("quality"):raise ValueError("Mesh result unavailable or rejected")
    output=a.get("output")
    if not isinstance(output,str):output=json.dumps(output,ensure_ascii=True)
    return {"mode":"model","model":"NeuralMesh / "+str(a.get("role","auto")),"answer":output,"origin":a.get("origin"),"execution":a.get("execution"),"run_id":result.get("runId")}

# Explicit opt-in, CC0 only; never dispatch restricted Gaia/HYG/DEM rows or history.
def catalogue_allowed(layer):
    return configured() and os.environ.get("POSSIBLY_MESH_CATALOGUE_CC0")=="1" and layer["source"]["license"]=="CC0-1.0" and layer["origin"]=="empirical"

def submit_catalogue(question,layer,index):
    if not catalogue_allowed(layer):raise ValueError("NeuralMesh catalogue dispatch requires opt-in and an empirical CC0 layer")
    # Dispatch only the current CC0 row, never previous chat history.
    row=layer["rows"][index]
    refs=retrieve(question,"science")
    context=json.dumps({"record_id":row["id"],"values":row["values"],"columns":layer["columns"],"frame":layer["frame"],"source":layer["source"],"limitations":layer["limitations"],"research":[{"source":x["source"],"summary":x["summary"]} for x in refs]},ensure_ascii=True)
    if len(context)>4000:raise ValueError("Catalogue context exceeds mesh bound")
    prompt="Use only supplied catalogue evidence. Return ONLY JSON with record_id, facts (copy ALL supplied values exactly as strings or null), explanation (brief conceptual explanation, no new numerical claims). Question: "+question
    result=call(payload={"clientRequestId":str(uuid.uuid4()),"message":prompt[:2000],"mode":"auto","context":context,"history":[],"memory":[],"feedback":[],"recordExperience":False})
    return {"mode":"catalogue-mesh","request_id":result["id"],"sources":[x["source"] for x in refs]}

def catalogue_status(request_id,layer,index):
    from .contract import canonical,hash_bytes
    if not catalogue_allowed(layer):raise ValueError("Catalogue dispatch no longer allowed")
    result=status(request_id)
    if result.get("mode")=="mesh":return {**result,"mode":"catalogue-mesh"}
    row=layer["rows"][index]
    try:proposal=json.loads(result["answer"])
    except (ValueError,TypeError):raise ValueError("Mesh output is not structured evidence")
    if not isinstance(proposal,dict) or proposal.get("record_id")!=row["id"] or proposal.get("facts")!=row["values"] or not isinstance(proposal.get("explanation"),str) or not proposal["explanation"].strip():
        raise ValueError("Mesh facts do not match selected catalogue record")
    facts="; ".join(k+": "+(str(v)+" "+layer["columns"][k] if v is not None else "not reported") for k,v in row["values"].items())
    return {**result,"mode":"catalogue-mesh-verified","record_id":row["id"],"layer_sha256":hash_bytes(canonical(layer)),"answer":row["label"]+" ["+row["id"]+"] — "+facts+"; "+layer["limitations"]+"\nModel explanation (not scientific evidence): "+proposal["explanation"][:1200],"facts":row["values"],"source":layer["source"],"model_fact_check":"exact match"}

def distributed_proof(result):
    """Require real multi-job execution metadata, not just a good answer."""
    e=result.get("execution") or {}
    return isinstance(e,dict) and type(e.get("jobs")) is int and e["jobs"]>=2 and type(e.get("accepted")) is int and e["accepted"]>=2 and bool(e.get("manifestSha")) and bool(result.get("run_id"))
