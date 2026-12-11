"""Opt-in loopback-only local rendering; one bounded job, no remote upload."""
import os,uuid,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from .atlas_cinema import snapshot,render
LOCK=threading.Lock()
POOL=ThreadPoolExecutor(max_workers=1)
JOBS={}
def enabled():
    return os.environ.get("POSSIBLY_LOCAL_CINEMA")=="1" and bool(os.environ.get("POSSIBLY_GODOT") and os.environ.get("POSSIBLY_GODRENDER_DIR"))
def submit(directory,key,candidate):
    if not enabled():raise RuntimeError("Local cinema is not configured")
    with LOCK:
        if any(j["status"]=="running" for j in JOBS.values()):raise RuntimeError("A cinema job is already running")
        if len(JOBS)>=16:raise RuntimeError("Local session job limit reached")
        scene=snapshot(directory,key,candidate)
        token=uuid.uuid4().hex
        root=Path(os.environ.get("POSSIBLY_CINEMA_DIR","out/local-cinema")).resolve()/token
        JOBS[token]={"status":"running","record_id":scene["record_id"],"key":key}
        def work():
            try:
                result=render(scene,root,os.environ["POSSIBLY_GODOT"],os.environ["POSSIBLY_GODRENDER_DIR"])
                with LOCK:JOBS[token]={**result,"status":"completed","media":"/api/game/cinema/"+token+"/media","path":root/"film/godrender_review.mp4"}
            except Exception:
                with LOCK:JOBS[token]={"status":"failed","error":"Local render or verification failed; inspect the local output directory"}
        POOL.submit(work)
    return {"status":"running","request_id":token}
def status(token):
    with LOCK:
        if token not in JOBS:raise KeyError(token)
        return {k:v for k,v in JOBS[token].items() if k!="path"}
def media(token):
    with LOCK:
        j=JOBS.get(token,{})
        if j.get("status")!="completed":raise KeyError(token)
        return j["path"]
