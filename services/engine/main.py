"""Browser transport for the existing PossiblyEngine core. Request-local state only."""
from __future__ import annotations
import base64
import io
import os
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from possibly.contract import ContractError, canonical, identity, parse
from possibly.store import Store
from possibly.navigator import snapshot, observe
from possibly.catalogue import load_layer, packet
from possibly.solver import exact_math, solve
from possibly.artifact_analysis import analyze

app = FastAPI(title="PossiblyEngine", docs_url=None, redoc_url=None, openapi_url=None)
ROOT = Path(__file__).resolve().parents[2]

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

class Observation(Strict):
    variable: str = Field(max_length=32)
    value: str = Field(max_length=80)
    kind: Literal["exact","stddev"] = "exact"
    sigma: str | None = Field(default=None,max_length=80)
    timestamp: str | None = Field(default=None,max_length=40)

class Navigation(Strict):
    domain: Literal["terrain","stellar"]
    observations: list[Observation] = Field(default_factory=list,max_length=12)
    candidate: int = Field(default=0,ge=0,le=63)
    limit: int | None = Field(default=None,ge=1,le=64)
    render_extent: Literal[32,96] = 32

class Catalogue(Strict):
    key: str = Field(min_length=1,max_length=64,pattern=r"^[a-z][a-z0-9-]*$")
    candidate: int = Field(default=0,ge=0,le=4095)
    column: str | None = Field(default=None,max_length=64)
    op: Literal["eq","ne","lt","le","gt","ge"] = "eq"
    value: str | None = Field(default=None,max_length=80)

class Arithmetic(Strict):
    group: Literal["rational","linear","constraint","probability","geometry","least_squares"]
    parameters: list[int] = Field(min_length=1,max_length=32)

class Solver(Strict):
    records: list[dict] = Field(min_length=3,max_length=40)
    state_id: str = Field(max_length=71)
    capability: Literal["finite","posterior","linear","range-fit"]
    config: dict
    limit: int = Field(default=64,ge=1,le=256)
    timeout_ms: int = Field(default=1500,ge=1,le=2000)

@app.exception_handler(ContractError)
def contract_error(request, exc):
    return JSONResponse({"detail":str(exc)[:300]},status_code=422)

def catalogue_dir():
    # Use a configured or existing local verified bundle; no automatic remote intake.
    value=os.environ.get("POSSIBLY_CATALOGUE_DIR")
    return Path(value) if value else ROOT / "out" / "catalogues"

def catalogue_list():
    directory=catalogue_dir()
    if not directory or not (directory/"manifest.json").is_file():
        return []
    try:
        manifest=parse((directory/"manifest.json").read_bytes())
        return [{"key": e["key"],"title":e["title"],"rows":e["rows"]} for e in manifest["layers"][:128]]
    except (ValueError,KeyError,TypeError,ContractError,OSError):
        return []

@app.get("/api/health")
def health():
    return {"service":"engine","status":"ready","solver_enabled":True,
            "catalogues":catalogue_list(),"artifact_upload_enabled":os.environ.get("POSSIBLY_ARTIFACT_UPLOAD","1")!="0",
            "storage":"request-local; browser-owned synthetic observation history",
            "capabilities":["terrain","stellar","finite","posterior","linear","range-fit","exact-math","synthetic-artifact"]}

class InverseRequest(Strict):
    model: Literal["stellar","planet","earth","life","molecule","artifact","math"]
    observations: list[Observation]=Field(default_factory=list,max_length=12)
    candidate: int=Field(default=0,ge=0,le=4095)
    limit: int | None=Field(default=None,ge=1,le=125)

@app.get("/api/possibility/models")
def inverse_models():
    from possibly.inverse import models
    return {"models":models()}

@app.post("/api/possibility/reconstruct")
def inverse_reconstruction(req:InverseRequest):
    from possibly.inverse import reconstruct
    return reconstruct(req.model,[o.model_dump() for o in req.observations],req.candidate,req.limit)

class AlternativeRef(Strict):
    observations: list[Observation]=Field(default_factory=list,max_length=12)
    candidate: int=Field(ge=0,le=4095)
    state_id: str=Field(pattern=r"^sha256:[0-9a-f]{64}$")
    candidate_id: str=Field(pattern=r"^sha256:[0-9a-f]{64}$")

class ComparisonRequest(Strict):
    model: Literal["stellar","planet","earth","life","molecule","artifact","math"]
    reference: AlternativeRef
    current: AlternativeRef

@app.post("/api/possibility/compare")
def compare_alternatives(req:ComparisonRequest):
    from possibly.inverse import compare
    return compare(req.model,req.reference.model_dump(),req.current.model_dump())

class NotebookRequest(Strict):
    model: Literal["stellar","planet","earth","life","molecule","artifact","math"]
    reference: AlternativeRef
    note: str=Field(default="",max_length=2000)

class NotebookVerify(Strict):
    entry: dict

class PossibilityAdvice(Strict):
    model: Literal["stellar","planet","earth","life","molecule","artifact","math"]
    reference: AlternativeRef
    question: str=Field(min_length=1,max_length=1500)
    provider: Literal["guide","nemotron","mesh"]="guide"

@app.post("/api/possibility/notebook")
def create_notebook(req:NotebookRequest):
    from possibly.possibility_intelligence import notebook
    return notebook(req.model,req.reference.model_dump(),req.note)

@app.post("/api/possibility/notebook/verify")
def verify_notebook(req:NotebookVerify):
    from possibly.possibility_intelligence import verify_entry
    try:return verify_entry(req.entry)
    except (KeyError,TypeError,ValueError) as exc:raise HTTPException(422,"Notebook verification failed") from exc

@app.post("/api/possibility/advice")
def possibility_advice(req:PossibilityAdvice):
    from possibly.possibility_intelligence import advise
    return advise(req.model,req.reference.model_dump(),req.question,req.provider)

@app.post("/api/possibility/advice/mesh/{request_id}")
def possibility_mesh_result(request_id:str,req:PossibilityAdvice):
    from possibly.possibility_intelligence import mesh_result
    try:return mesh_result(req.model,req.reference.model_dump(),request_id)
    except (OSError,ValueError,TypeError,KeyError) as exc:raise HTTPException(503,"Mesh result unavailable or failed independent verification") from exc

@app.get("/api/possibility/runtime")
def possibility_runtime():
    from possibly.mesh_bridge import configured
    from urllib.parse import urlsplit
    endpoint=os.environ.get("POSSIBLY_GUIDE_URL","")
    return {"notebook":"browser-local verified replay","scientific_store":bool(os.environ.get("POSSIBLY_SCIENTIFIC_DB")),"catalogue_layers":len(catalogue_list()),"nemotron_configured":urlsplit(endpoint).hostname in ("127.0.0.1","::1","localhost"),"mesh_configured":configured(),"rights":"synthetic public; empirical catalogue data only when explicitly provisioned"}

@app.post("/api/navigate")
def navigate(req:Navigation):
    with tempfile.TemporaryDirectory(prefix="possibly-") as td:
        with Store(Path(td)/"state.sqlite") as store:
            result=snapshot(store,req.domain)
            log=[]
            for o in req.observations:
                stamp=o.timestamp or datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00","Z")
                result=observe(store,req.domain,result["state_id"],o.variable,o.value,o.kind,o.sigma,timestamp=stamp)
                log.append({**o.model_dump(),"timestamp":stamp})
            result=snapshot(store,req.domain,result["state_id"],req.candidate,req.limit)
            if req.domain=="terrain" and req.render_extent==96 and result["geometry"]["terrain"] is not None:
                from research.worlds.world import field, digest
                t=result["geometry"]["terrain"]
                # Expand the same deterministic world; the original probe positions stay fixed.
                grid=field(int(t["seed"]),96,-32,-32)
                t.update({"size":96,"heights":grid.tolist(),"probes":[[x+32,y+32] for x,y in t["probes"]],"origin":[-32,-32],"grid_sha256":digest(grid)})
            return {**result,"observation_log":log,"storage":"replayed synthetic session; no remote persistence"}

@app.post("/api/catalogue")
def catalogue(req:Catalogue):
    directory=catalogue_dir()
    if not directory or not (directory/"manifest.json").is_file():
        raise HTTPException(503,"No scientific catalogue bundle configured")
    layer=load_layer(directory,req.key)
    filters=[]
    if req.column is not None:
        if req.column not in layer["columns"] or req.value is None:
            raise HTTPException(422,"Unknown column or missing filter value")
        filters=[{"column":req.column,"op":req.op,"value":req.value,"unit":layer["columns"][req.column]}]
    elif req.value is not None:
        raise HTTPException(422,"Filter column required")
    with tempfile.TemporaryDirectory(prefix="possibly-") as td:
        with Store(Path(td)/"state.sqlite") as store:
            return packet(store,layer,req.candidate,filters)

@app.post("/api/math")
def arithmetic(req:Arithmetic):
    n=len(req.parameters)
    arity={"rational":4,"linear":3,"constraint":2,"probability":2,"geometry":6}
    if (req.group in arity and n!=arity[req.group]) or any(abs(x)>1000000 for x in req.parameters):
        raise HTTPException(422,"Invalid or out-of-bounds parameters")
    try:
        return {"group":req.group,"parameters":req.parameters,"result":exact_math(req.group,req.parameters)}
    except (ValueError,ArithmeticError) as exc:
        raise HTTPException(422,"Invalid arithmetic input") from exc

@app.post("/api/solve")
def custom_solver(req:Solver):
    # No arbitrary Python or file paths. All records pass the native contract/store.
    # External-source claims in user-supplied records are disallowed at this boundary.
    if len(canonical(req.records)) + len(canonical(req.config)) > 65536:
        raise HTTPException(413,"Solver input exceeds 64 KiB")
    for rec in req.records:
        body=rec.get("body",{})
        if rec.get("kind") in ("source","evidence") and body.get("origin") not in ("synthetic","authored","computed","unknown"):
            raise HTTPException(422,"Only synthetic/authored/computed/unknown records are allowed")
        if rec.get("kind")=="render":
            raise HTTPException(422,"Render records are not accepted")
    with tempfile.TemporaryDirectory(prefix="possibly-") as td:
        with Store(Path(td)/"state.sqlite") as store:
            store.append_many(req.records)
            result=solve(store,req.state_id,req.capability,req.config,limit=req.limit,timeout_ms=req.timeout_ms)
            return {"receipt":result,"receipt_id":identity(result),"input_provenance":"caller-supplied; not independently verified"}

def artifact_result(source,root):
    from PIL import Image
    with Image.open(source) as image:
        if image.width*image.height>1_000_000:
            raise HTTPException(413,"Web analysis limit is 1 million source pixels; use native for larger files")
    r=analyze(source,root)
    previews={}
    for name,path in r["layers"].items():
        with Image.open(path) as img:
            img.thumbnail((384,384))
            out=io.BytesIO()
            img.save(out,format="PNG")
            previews[name]="data:image/png;base64,"+base64.b64encode(out.getvalue()).decode("ascii")
    return {"receipt":{**r,"layers":list(previews)},"previews":previews,
            "preview_note":"Display-only thumbnails; metrics computed on original source pixels. No source or result stored by app after request."}

@app.get("/api/artifact/sample")
def artifact_sample():
    import numpy as np
    from PIL import Image
    with tempfile.TemporaryDirectory(prefix="possibly-artifact-") as td:
        root=Path(td); source=root/"sample.png"
        y,x=np.indices((128,128))
        Image.fromarray(np.uint8(127+100*np.cos(2*np.pi*x/16))).save(source)
        return {**artifact_result(source,root),"origin":"synthetic 16-pixel periodic calibration fixture"}

@app.post("/api/artifact/analyze")
async def artifact_upload(request:Request):
    if os.environ.get("POSSIBLY_ARTIFACT_UPLOAD","1")=="0":
        raise HTTPException(403,"Image upload explicitly disabled by operator")
    from PIL import Image, UnidentifiedImageError
    from starlette.concurrency import run_in_threadpool
    with tempfile.TemporaryDirectory(prefix="possibly-artifact-") as td:
        root=Path(td); source=root/"source"
        size=0
        with source.open("wb") as f:
            async for chunk in request.stream():
                size+=len(chunk)
                if size>2_000_000:
                    raise HTTPException(413,"Image exceeds 2 MB")
                f.write(chunk)
        try:
            return await run_in_threadpool(artifact_result,source,root)
        except (UnidentifiedImageError,Image.DecompressionBombError,ValueError,OSError) as exc:
            raise HTTPException(422,"Unsupported or invalid image") from exc


# Game facade: replay verified mission evidence using the existing solver.
from possibly.game import MISSIONS, mission, mission_list
from possibly.guide import answer as guide_answer
class GameRequest(Strict):
    mission: Literal["lost-valley","lost-star"]
    count: int = Field(default=0,ge=0,le=3)
    candidate: int = Field(default=0,ge=0,le=63)
class GuideTurn(Strict):
    role: Literal["user","assistant"]
    content: str = Field(min_length=1,max_length=1500)
class GuideRequest(GameRequest):
    question: str = Field(min_length=1,max_length=1500)
    history: list[GuideTurn] = Field(default_factory=list,max_length=6)
    provider: Literal["guide","mesh"]="guide"

@app.get("/api/game/missions")
def games():
    return {"missions":mission_list(),"catalogues":catalogue_list(),"guide_model_configured":bool(os.environ.get("POSSIBLY_GUIDE_URL")),"guide_runner_configured":bool(os.environ.get("POSSIBLY_GUIDE_GITHUB_TOKEN")),"mesh_configured":bool(os.environ.get("POSSIBLY_MESH_URL") and os.environ.get("POSSIBLY_MESH_TOKEN"))}

@app.post("/api/game/mission")
def game_state(req:GameRequest):
    return mission(req.mission,req.count,req.candidate)

@app.post("/api/game/guide")
def game_guide(req:GuideRequest):
    state=mission(req.mission,req.count,req.candidate)
    try:
        if req.provider=="mesh":
            from possibly.mesh_bridge import submit,configured
            if not configured():raise HTTPException(503,"NeuralMesh endpoint and server credential not configured")
            return submit(req.question,state,[x.model_dump() for x in req.history])
        return guide_answer(req.question,state,[x.model_dump() for x in req.history])
    except (OSError,ValueError,KeyError,TypeError) as exc:
        raise HTTPException(503,"Guide model unavailable; science engine is still available") from exc

@app.get("/api/game/guide/status/{request_id}")
def guide_job_status(request_id:str):
    from possibly.guide_runner import status
    try:
        return status(request_id)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        raise HTTPException(503,"Guide runner unavailable or failed") from exc

class RouteRequest(Strict):
    seed: int=Field(ge=0,le=63)

@app.post("/api/game/route")
def game_route(req:RouteRequest):
    from research.worlds.world import field, digest
    from research.worlds.benchmark import search, path_cost
    grid=field(req.seed,96,-32,-32)
    start=(39,35);goal=(59,61)
    cost,route,expanded=search(grid,start,goal,True)
    oracle,_,_=search(grid,start,goal,False)
    if cost!=oracle or cost!=path_cost(grid,route):raise HTTPException(500,"Route validation mismatch")
    return {"seed":req.seed,"cost":cost,"expanded":expanded,"points":[[x-47.5,float(grid[y,x])*.14-5.75,-(y-47.5)] for y,x in route],"grid_sha256":digest(grid),"source":"research/worlds/benchmark.py","interpretation":"Optimal four-neighbor route in this synthetic cost model; not physical travel time"}

@app.get("/api/game/wave")
def game_wave():
    from research.worlds.benchmark import wave_sequence
    r=wave_sequence(32,4)
    return {**r,"frames":[f.round(6).tolist() for f in r["frames"]],"source":"research/worlds/benchmark.py","interpretation":"Periodic linear wave with constant speed; normalized synthetic space and time"}


# Observatory stations. All data access and numerical work stay in the scientific engine.
class ImageExperiment(Strict):
    trial: int=Field(default=0,ge=0,le=5)
    stage: int=Field(default=0,ge=0,le=3)
class OrbitExperiment(Strict):
    eccentricity: Literal["0","0.25","0.5","0.75"]="0"

@app.post("/api/game/image-experiment")
def game_image_experiment(req:ImageExperiment):
    from possibly.game_labs import image_experiment
    return image_experiment(req.trial,req.stage)

@app.post("/api/game/orbit")
def game_orbit(req:OrbitExperiment):
    from possibly.game_labs import orbit_experiment
    return orbit_experiment(req.eccentricity)

class StellarNeighborhood(Strict):
    release: Literal["DR3","DR4"]
    center: list[float] = Field(min_length=3,max_length=3)
    radius: float = Field(default=120,gt=0,le=600)
    limit: int = Field(default=768,ge=1,le=768)

@app.post("/api/game/stellar/neighborhood")
def stellar_neighborhood(req:StellarNeighborhood,request:Request):
    from possibly.stellar_stream import neighborhood
    if os.environ.get("POSSIBLY_GAIA_STREAM")!="1" or not request.client or request.client.host not in ("127.0.0.1","::1"):
        raise HTTPException(403,"Local noncommercial stellar streaming is not enabled")
    try:return neighborhood(catalogue_dir(),req.release,req.center,req.radius,req.limit)
    except (OSError,ValueError,KeyError,TypeError) as exc:raise HTTPException(422,str(exc)[:160]) from exc

class StellarPage(Strict):
    release: Literal["DR3","DR4"]
    level: int=Field(ge=0,le=12)
    pixel: int=Field(ge=0,le=201326591)
    limit: int=Field(default=256,ge=1,le=768)
    cursor: str | None=Field(default=None,max_length=1024)

@app.post("/api/game/stellar/page")
def stellar_page(req:StellarPage,request:Request):
    from possibly.scientific_store import ScientificStore
    from possibly.stellar_hierarchy import page
    from possibly.contract import hash_bytes
    if os.environ.get("POSSIBLY_GAIA_STREAM")!="1" or not request.client or request.client.host not in ("127.0.0.1","::1") or request.url.hostname not in ("127.0.0.1","::1","localhost"):
        raise HTTPException(403,"Local noncommercial catalogue browsing only")
    origin=request.headers.get("origin")
    if origin and origin!=str(request.base_url).rstrip("/"):
        raise HTTPException(403,"Cross-origin catalogue request denied")
    db=os.environ.get("POSSIBLY_SCIENTIFIC_DB")
    if not db:raise HTTPException(503,"Start with --scientific-db")
    try:
        signature=hash_bytes((catalogue_dir()/"manifest.json").read_bytes())
        with ScientificStore(db,create=False) as store:
            return page(store,req.release,req.level,req.pixel,req.limit,req.cursor,expected_manifest=signature)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        raise HTTPException(422,str(exc)[:160]) from exc

class CrossCatalogueRequest(Strict):
    key: str=Field(min_length=1,max_length=64,pattern=r"^[a-z][a-z0-9-]*$")
    candidate: int=Field(ge=0,le=4095)
    radius_arcsec: float=Field(default=30,gt=0,le=120)

def local_catalogue_access(request:Request):
    return (os.environ.get("POSSIBLY_GAIA_STREAM")=="1" and request.client and request.client.host in ("127.0.0.1","::1")
            and request.url.hostname in ("127.0.0.1","::1","localhost")
            and (not request.headers.get("origin") or request.headers["origin"]==str(request.base_url).rstrip("/")))

@app.post("/api/game/atlas/associations")
def cross_catalogue(req:CrossCatalogueRequest,request:Request):
    from possibly.cross_catalogue import associations
    if not local_catalogue_access(request):raise HTTPException(403,"Local scientific associations only")
    try:return associations(catalogue_dir(),req.key,req.candidate,req.radius_arcsec)
    except (OSError,ValueError,KeyError,TypeError) as exc:raise HTTPException(422,str(exc)[:160]) from exc

class StellarReconstructionRequest(Strict):
    key: str=Field(min_length=1,max_length=64,pattern=r"^[a-z][a-z0-9-]*$")
    candidate: int=Field(ge=0,le=4095)
    offset_years: float=Field(default=0,ge=-100,le=100)

@app.post("/api/game/stellar/reconstruct")
def stellar_reconstruction(req:StellarReconstructionRequest,request:Request):
    from possibly.stellar_reconstruction import reconstruct,photometry_context,color_sample
    if not local_catalogue_access(request):raise HTTPException(403,"Local scientific reconstruction only")
    try:
        directory=catalogue_dir();d=load_layer(directory,req.key)
        if req.candidate>=len(d["rows"]):raise ValueError("Selection outside layer")
        sample=color_sample(photometry_context(directory),req.key,d["rows"][req.candidate]["id"])
        return reconstruct(d,req.candidate,req.offset_years,phot=sample)
    except (OSError,ValueError,KeyError,TypeError) as exc:raise HTTPException(422,str(exc)[:160]) from exc

@app.post("/api/game/atlas")
def game_atlas(req:Catalogue):
    from possibly.game_labs import atlas_geometry
    directory=catalogue_dir()
    if not (directory/"manifest.json").is_file():
        raise HTTPException(503,"Scientific catalogue bundle not provisioned")
    layer=load_layer(directory,req.key)
    if req.candidate>=len(layer["rows"]):raise HTTPException(422,"Selection outside layer")
    from possibly.terrain_imagery import attach
    from possibly.stellar_reconstruction import enrich_atlas
    return enrich_atlas(directory,layer,attach(directory,atlas_geometry(layer,req.candidate)))

@app.get("/api/game/exploration")
def exploration_stations():
    from possibly.exploration import stations
    return {"schema":"possibly.exploration-stations.v1","domains":stations(catalogue_list()),"synthetic_labs":["lost-star","lost-valley","orbit","wave","artifact","solver"]}

class DiscoveryRequest(Strict):
    key: str=Field(min_length=1,max_length=64,pattern=r"^[a-z][a-z0-9-]*$")
    candidate: int=Field(ge=0,le=4095)
    challenge_id: str | None=Field(default=None,max_length=64)
    answer: str | None=Field(default=None,max_length=80)

@app.post("/api/game/exploration/discovery")
def discovery_check(req:DiscoveryRequest):
    from possibly.exploration import discovery,verify_discovery
    layer=load_layer(catalogue_dir(),req.key)
    if req.challenge_id is None:
        result=discovery(layer,req.candidate)
        if result is None:raise HTTPException(422,"No reported measurements in selected row")
        return {k:v for k,v in result.items() if k!="answer"}
    if req.answer is None:raise HTTPException(422,"Answer required")
    return verify_discovery(layer,req.candidate,req.challenge_id,req.answer)

class AtlasGuideRequest(Strict):
    key: str = Field(min_length=1,max_length=64,pattern=r"^[a-z][a-z0-9-]*$")
    candidate: int = Field(default=0,ge=0,le=4095)
    question: str = Field(min_length=1,max_length=1500)
    history: list[GuideTurn] = Field(default_factory=list,max_length=6)

@app.post("/api/game/atlas/guide")
def game_atlas_guide(req:AtlasGuideRequest,request:Request):
    from possibly.guide import catalogue_answer
    directory=catalogue_dir()
    if not (directory/"manifest.json").is_file():
        raise HTTPException(503,"Scientific catalogue bundle not provisioned")
    layer=load_layer(directory,req.key)
    if req.candidate>=len(layer["rows"]):
        raise HTTPException(422,"Selection outside layer")
    answer=catalogue_answer(req.question,layer,req.candidate,[x.model_dump() for x in req.history])
    if local_catalogue_access(request) and any(w in req.question.lower() for w in ("crossmatch","cross-match","catalogue","catalog","counterpart","related","association","other source","same star","same object")):
        from possibly.cross_catalogue import associations,family
        if family(req.key):
            result=associations(directory,req.key,req.candidate)
            answer["associations"]=result
            if result["source"]:
                summary=[]
                for g in result["groups"]:
                    if g["candidates"]:
                        best=g["candidates"][0]
                        summary.append(g["family"]+": "+str(g["matching"])+" angular candidates; closest "+best["target"]["label"]+" ("+format(best["separation_arcsec"],".3f")+" arcsec)")
                answer["answer"]+=" Cross-catalogue search: "+("; ".join(summary) if summary else "No angular candidates within the bounded sample.")+". "+result["limitations"]
    return answer

@app.get("/api/game/mesh/status/{request_id}")
def mesh_job_status(request_id:str):
    from possibly.mesh_bridge import status,configured
    if not configured():raise HTTPException(503,"NeuralMesh not configured")
    try:return status(request_id)
    except (OSError,ValueError,KeyError,TypeError) as exc:raise HTTPException(503,"Mesh execution failed or unavailable") from exc

class ResearchRequest(Strict):
    job: Literal["cinematic","generation","navigation","visual","catalogues","worlds"]
@app.get("/api/game/research")
def research_jobs():
    from possibly.research_runner import job_list
    return {"jobs":job_list(),"runner_configured":bool(os.environ.get("POSSIBLY_GUIDE_GITHUB_TOKEN"))}
@app.post("/api/game/research/run")
def research_run(req:ResearchRequest):
    from possibly.research_runner import submit
    try:return submit(req.job)
    except (OSError,ValueError,KeyError) as exc:raise HTTPException(503,"Research runner credential or workflow unavailable") from exc
@app.get("/api/game/research/status/{job}/{request_id}")
def research_status(job:str,request_id:str):
    from possibly.research_runner import JOBS,status
    if job not in JOBS:raise HTTPException(404,"Unknown experiment")
    try:return status(job,request_id)
    except (OSError,ValueError,KeyError) as exc:raise HTTPException(503,"Research runner unavailable") from exc

def require_local_cinema(request:Request):
    from possibly.cinema_service import enabled
    if not enabled() or not request.client or request.client.host not in ("127.0.0.1","::1") or request.url.hostname not in ("localhost","127.0.0.1","::1"):
        raise HTTPException(503,"Local GodRender cinema requires an explicitly configured loopback server")
    origin=request.headers.get("origin")
    if origin and origin!=str(request.base_url).rstrip("/"):
        raise HTTPException(403,"Cross-origin cinema request denied")

@app.post("/api/game/cinema")
def cinema_submit(req:Catalogue,request:Request):
    require_local_cinema(request)
    from possibly.cinema_service import submit
    try:return submit(catalogue_dir(),req.key,req.candidate)
    except (RuntimeError,OSError,ValueError) as exc:raise HTTPException(503,str(exc)[:160]) from exc

@app.get("/api/game/cinema/{token}")
def cinema_status(token:str,request:Request):
    require_local_cinema(request)
    from possibly.cinema_service import status
    try:return status(token)
    except KeyError:raise HTTPException(404,"Unknown cinema job")

@app.get("/api/game/cinema/{token}/media")
def cinema_media(token:str,request:Request):
    require_local_cinema(request)
    from possibly.cinema_service import media
    from fastapi.responses import FileResponse
    try:return FileResponse(media(token),media_type="video/mp4")
    except KeyError:raise HTTPException(404,"Verified cinema unavailable")

@app.get("/api/game/ambience/{profile}")
def game_ambience(profile:str):
    from possibly.presentation import PROFILES,ambience
    from fastapi.responses import Response
    if profile not in PROFILES:raise HTTPException(404,"Unknown artistic soundscape")
    return Response(ambience(profile,seconds=8,rate=24000),media_type="audio/wav",headers={"Cache-Control":"public, max-age=86400","X-Audio-Origin":"artistic-synthesis-not-observation"})

class AtlasMeshRequest(Strict):
    key: str=Field(min_length=1,max_length=64,pattern=r"^[a-z][a-z0-9-]*$")
    candidate: int=Field(ge=0,le=4095)
    question: str=Field(min_length=1,max_length=1500)

@app.post("/api/game/atlas/mesh")
def atlas_mesh(req:AtlasMeshRequest):
    from possibly.mesh_bridge import submit_catalogue
    layer=load_layer(catalogue_dir(),req.key)
    if req.candidate>=len(layer["rows"]):raise HTTPException(422,"Selection outside layer")
    try:return submit_catalogue(req.question,layer,req.candidate)
    except (OSError,ValueError,KeyError,TypeError) as exc:raise HTTPException(503,"Catalogue NeuralMesh unavailable or not permitted") from exc

@app.post("/api/game/atlas/mesh/status/{request_id}")
def atlas_mesh_status(request_id:str,req:Catalogue):
    from possibly.mesh_bridge import catalogue_status
    layer=load_layer(catalogue_dir(),req.key)
    if req.candidate>=len(layer["rows"]):raise HTTPException(422,"Selection outside layer")
    try:return catalogue_status(request_id,layer,req.candidate)
    except (OSError,ValueError,KeyError,TypeError) as exc:raise HTTPException(503,"Catalogue specialist unavailable or failed evidence validation") from exc
