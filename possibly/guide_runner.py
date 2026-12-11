"""Optional finite GitHub Actions guide evaluation jobs; no permanent runner daemon."""
import os
import json
import re
import uuid
import io
import zipfile
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError

REPO="SouthPaw302/PossiblyEngine"
BASE="https://api.github.com/repos/"+REPO
WORKFLOW="guide-cpu.yml"

def gh(path,body=None,opener=None):
    token=os.environ.get("POSSIBLY_GUIDE_GITHUB_TOKEN")
    if not token: raise OSError("Runner credential unavailable")
    request=Request(BASE+path,data=None if body is None else json.dumps(body).encode(),headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","Content-Type":"application/json","User-Agent":"PossiblyEngine-Guide"})
    return (opener.open if opener else urlopen)(request,timeout=15)

def submit(question,state,history):
    request_id=uuid.uuid4().hex
    payload={"question":question,"mission":state["mission"],"count":len(state["clues"]),"history":list(history)[-6:]}
    if state.get("mission")=="universe":payload["universe_context"]=state["universe_context"]
    # Inputs are visible to repository collaborators; no secrets, uploaded images or private data.
    with gh("/actions/workflows/"+WORKFLOW+"/dispatches",{"ref":os.environ.get("POSSIBLY_GUIDE_REF","main"),"inputs":{"request_id":request_id,"payload":json.dumps(payload,ensure_ascii=True)}}) as r:
        if r.status not in (200,204):raise OSError("Workflow dispatch failed")
    return {"mode":"runner","request_id":request_id}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def status(request_id):
    if not re.fullmatch(r"[0-9a-f]{32}",request_id):raise ValueError("Invalid request ID")
    with gh("/actions/workflows/"+WORKFLOW+"/runs?event=workflow_dispatch&per_page=100") as r: runs=json.load(r)["workflow_runs"]
    run=next((x for x in runs if x["display_title"]=="Guide "+request_id),None)
    if run is None or run["status"]!="completed":return {"mode":"runner","request_id":request_id}
    if run["conclusion"]!="success":raise OSError("Guide runner failed")
    with gh(f"/actions/runs/{run['id']}/artifacts") as r: artifacts=json.load(r)["artifacts"]
    item=next((a for a in artifacts if a["name"]=="guide-"+request_id and not a["expired"]),None)
    if item is None:raise OSError("Guide result missing")
    # Do not forward the GitHub token to the signed artifact storage URL.
    try:
        with gh(f"/actions/artifacts/{item['id']}/zip",opener=build_opener(NoRedirect())) as r: data=r.read(256000)
    except HTTPError as e:
        if e.code not in (301,302,303,307,308):raise
        location=e.headers["Location"]
        if not location.startswith("https://"):raise OSError("Invalid artifact redirect")
        with urlopen(location,timeout=15) as r:data=r.read(256000)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        info=z.getinfo("guide-result.json")
        if info.file_size>128000:raise ValueError("Oversized guide receipt")
        result=json.loads(z.read(info))
    if result.get("mode")!="model" or not isinstance(result.get("answer"),str):raise ValueError("Invalid runner answer")
    return {**result,"run_id":run["id"]}
