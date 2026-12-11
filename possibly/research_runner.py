"""Dispatch original research workflows, not an imitation of their computation."""
import os,json,re,uuid
from .guide_runner import gh
JOBS={"cinematic":{"title":"GodRender · cinematic replay","workflow":"step-13-cinematic.yml"},"generation":{"title":"Diffusion · constrained generation","workflow":"step-17-generation.yml"},"navigation":{"title":"Neural visual navigation","workflow":"step-18-navigation.yml"},"visual":{"title":"CLIP / SigLIP / ViT benchmark","workflow":"step-15-visual.yml"},"catalogues":{"title":"Scientific data restoration","workflow":"step-28-adapters.yml"},"worlds":{"title":"Parallel procedural world research","workflow":"step-23-worlds.yml"}}
def job_list():
    return [{"id":k,"title":v["title"],"url":"https://github.com/SouthPaw302/PossiblyEngine/actions/workflows/"+v["workflow"]} for k,v in JOBS.items()]
def submit(job):
    request_id=uuid.uuid4().hex
    with gh("/actions/workflows/"+JOBS[job]["workflow"]+"/dispatches",{"ref":"main","inputs":{"request_id":request_id}}) as r:
        if r.status not in (200,204):raise OSError("Dispatch failed")
    return {"request_id":request_id,"status":"submitted"}
def status(job,request_id):
    if not re.fullmatch("[0-9a-f]{32}",request_id):raise ValueError("Invalid request ID")
    with gh("/actions/workflows/"+JOBS[job]["workflow"]+"/runs?event=workflow_dispatch&branch=main&per_page=100") as r:
        runs=json.load(r)["workflow_runs"]
    run=next((x for x in runs if x["display_title"]=="Observatory "+request_id and x["head_branch"]=="main"),None)
    if not run:return {"status":"awaiting-run","request_id":request_id}
    result={"status":run["status"],"conclusion":run.get("conclusion"),"url":run["html_url"],"run_id":run["id"],"commit":run["head_sha"]}
    if run["status"]=="completed":
        with gh(f"/actions/runs/{run['id']}/artifacts") as r:
            result["artifacts"]=[{"name":a["name"],"id":a["id"],"expired":a["expired"],"url":"https://github.com/SouthPaw302/PossiblyEngine/actions/runs/"+str(run["id"])+"/artifacts/"+str(a["id"])} for a in json.load(r)["artifacts"]]
    return result
