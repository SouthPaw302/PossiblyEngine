"""Use the existing NeuralMesh cabin, not a competing orchestration stack."""
import json,os,uuid
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from .guide import retrieve

def configured():
    return bool(os.environ.get("POSSIBLY_MESH_URL") and os.environ.get("POSSIBLY_MESH_TOKEN"))

def call(query="",payload=None):
    endpoint=os.environ["POSSIBLY_MESH_URL"].rstrip("/")
    if not endpoint.startswith("https://") and not endpoint.startswith("http://127.0.0.1:"):raise ValueError("Invalid mesh endpoint")
    headers={"Authorization":"Bearer "+os.environ["POSSIBLY_MESH_TOKEN"],"Content-Type":"application/json"}
    with urlopen(Request(endpoint+query,data=None if payload is None else json.dumps(payload).encode(),headers=headers),timeout=20) as r:
        return json.loads(r.read(2_000_000))

def submit(question,state,history):
    refs=retrieve(question,state["domain"])
    context=json.dumps({"mission":state["title"],"remaining":state["count"],"clues":state["clues"],"display_context_unverified":state.get("universe_context"),"research":[{"path":x["source"],"summary":x["summary"]} for x in refs]},ensure_ascii=True)
    result=call(payload={"clientRequestId":str(uuid.uuid4()),"message":question[:1500],"mode":"auto","context":context[:4000],"history":[{"role":x["role"],"content":x["content"][:1000]} for x in history[-3:]],"memory":[],"feedback":[],"recordExperience":False})
    return {"mode":"mesh","request_id":result["id"],"sources":[x["source"] for x in refs]}

def status(request_id):
    uuid.UUID(request_id)
    result=call("?"+urlencode({"id":request_id,"activity":"1","skipPreview":"1"}))
    if result.get("status")!="completed" and "answer" not in result:
        return {"mode":"mesh","request_id":request_id,"activity":result.get("activity"),"run_id":result.get("runId"),"status":result.get("status")}
    a=result.get("answer")
    if not a or a.get("error") or a.get("quality"):raise ValueError("Mesh result unavailable or rejected")
    output=a.get("output")
    if not isinstance(output,str):output=json.dumps(output,ensure_ascii=True)
    return {"mode":"model","model":"NeuralMesh / "+str(a.get("role","auto")),"answer":output,"origin":a.get("origin"),"execution":a.get("execution"),"run_id":result.get("runId")}
