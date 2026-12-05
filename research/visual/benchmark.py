"""Step 15: independent visual retrieval benchmark; no weights or private inputs published."""
import argparse, hashlib, json, math, resource, time, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from huggingface_hub import HfApi, hf_hub_download
import onnxruntime as ort
import yaml

HERE=Path(__file__).parent
SEED=30215
SHAPES=("circle","square","triangle","diamond")
COLORS=((235,90,58),(54,188,140),(75,126,240))
N=12
SIZE=224
def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1<<20),b""): h.update(block)
    return h.hexdigest()
def dump(path,data):
    path.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
def require(c,m):
    if not c: raise ValueError(m)
def render(identity,variant):
    shape=identity//3; color=identity%3
    rng=np.random.default_rng(SEED+identity*100+variant)
    bg=(24,31,45) if variant!=3 else (218,222,230)
    im=Image.new("RGB",(SIZE,SIZE),bg); d=ImageDraw.Draw(im)
    x,y=(112,112) if variant==0 else (112+int(rng.integers(-22,23)),112+int(rng.integers(-22,23)))
    r=55 if variant==0 else int(rng.integers(43,63))
    fill=COLORS[color]
    if shape==0: d.ellipse((x-r,y-r,x+r,y+r),fill=fill)
    elif shape==1: d.rectangle((x-r,y-r,x+r,y+r),fill=fill)
    elif shape==2: d.polygon([(x,y-r),(x-r,y+r),(x+r,y+r)],fill=fill)
    else: d.polygon([(x,y-r),(x-r,y),(x,y+r),(x+r,y)],fill=fill)
    if variant==2: im=im.rotate(int(rng.integers(-20,21)),resample=Image.Resampling.BICUBIC,fillcolor=bg).filter(ImageFilter.GaussianBlur(0.7))
    if variant==3:
        arr=np.array(im,dtype=np.int16)+rng.normal(0,6,(SIZE,SIZE,3)).astype(np.int16)
        im=Image.fromarray(np.clip(arr,0,255).astype(np.uint8))
    return im
def norm(x):
    x=np.asarray(x,dtype=np.float32)
    require(x.ndim==2 and np.isfinite(x).all(),"invalid vectors")
    n=np.linalg.norm(x,axis=1,keepdims=True)
    require(np.all(n>1e-10),"zero vectors")
    return x/n
def hand(im):
    a=np.asarray(im.resize((32,32)),dtype=np.float32)/255
    border=np.median(np.concatenate([a[0],a[-1],a[:,0],a[:,-1]]),axis=0)
    m=np.linalg.norm(a-border,axis=-1)>.26
    if not m.any(): return np.zeros(67,dtype=np.float32)
    y,x=np.where(m); crop=Image.fromarray(m[y.min():y.max()+1,x.min():x.max()+1].astype(np.uint8)*255).resize((8,8))
    silhouette=np.asarray(crop,dtype=np.float32).ravel()/255
    # Comparable weighted shape and color, invariant to gross translation.
    return np.r_[silhouette/8,a[m].mean(0)]
def get_model(model,cache,out):
    api=HfApi()
    info=api.model_info(model["repository"],revision=model["revision"],files_metadata=True)
    require(info.sha==model["revision"],"revision mismatch")
    rec=next(x for x in info.siblings if x.rfilename==model["artifact"])
    expected=rec.lfs.sha256 if rec.lfs else None
    require(expected and rec.size and 0<rec.size<250_000_000,"unverified or oversized artifact")
    if model.get("sha256"): require(expected==model["sha256"],"independent digest mismatch")
    t=time.perf_counter()
    weight=hf_hub_download(model["repository"],model["artifact"],revision=info.sha,cache_dir=cache)
    require(Path(weight).stat().st_size==rec.size and sha(weight)==expected,"downloaded graph mismatch")
    pre=hf_hub_download(model["repository"],"preprocessor_config.json",revision=info.sha,cache_dir=cache)
    cfg=json.loads(Path(pre).read_text())
    card=info.card_data.to_dict() if info.card_data else {}
    upstream=api.model_info(model["upstream"])
    uc=upstream.card_data.to_dict() if upstream.card_data else {}
    # An inferred Hub badge is not equivalent to explicit pinned-card metadata.
    review=model.get("license_review")
    card_hash=None; raw_license=None; raw_base=None
    if review:
        card_file=hf_hub_download(model["repository"],"README.md",revision=info.sha,cache_dir=cache)
        card_hash=sha(card_file)
        raw=Path(card_file).read_text(encoding="utf-8").splitlines()
        require(raw and raw[0].strip()=="---","pinned card front matter missing")
        end=next((i for i in range(1,len(raw)) if raw[i].strip()=="---"),None)
        require(end is not None,"pinned card front matter incomplete")
        meta=yaml.safe_load("\n".join(raw[1:end]))
        require(isinstance(meta,dict),"invalid pinned card metadata")
        raw_license=meta.get("license"); raw_base=meta.get("base_model")
        require(raw_base==review["required_base_model"],"pinned conversion base mismatch")
        require(raw_license in review["allowed_pinned_card_declarations"] and card.get("license") in review["allowed_pinned_card_declarations"],"unexpected explicit license declaration; review required")
        require(raw_license is None or card.get("license") is None or raw_license==card.get("license"),"conflicting explicit license declarations")
    else:
        require(not model.get("expected_license") or card.get("license")==model["expected_license"],"converted license declaration mismatch")
    identity={"repo":model["repository"],"revision":info.sha,"artifact":model["artifact"],"bytes":rec.size,"sha256":expected,"processor_sha256":sha(pre),"converted_license":card.get("license"),"upstream_repo":model["upstream"],"upstream_observed_revision":upstream.sha,"upstream_declared_license":uc.get("license"),"conversion_base_revision":"not independently established","redistribution":"hold","pinned_readme_sha256":card_hash,"pinned_readme_declared_license":raw_license,"pinned_readme_base_model":raw_base,"license_review_scope":"research only; no release clearance"}
    dump(out/"identity.json",identity)
    print("VISUAL_IDENTITY "+json.dumps(identity,sort_keys=True),flush=True)
    return weight,cfg,identity,(time.perf_counter()-t)*1000
def preprocess(images,cfg):
    require(cfg.get("do_normalize",True) and cfg.get("do_rescale",True),"unsupported normalization")
    size=cfg.get("crop_size",cfg.get("size",{}))
    if isinstance(size,int): size={"height":size,"width":size}
    h=size.get("height",size.get("shortest_edge",224)); w=size.get("width",size.get("shortest_edge",224))
    require(h==w==224,"unexpected image size")
    mean=np.asarray(cfg["image_mean"],dtype=np.float32); std=np.asarray(cfg["image_std"],dtype=np.float32)
    require(mean.shape==std.shape==(3,) and np.all(std>0),"processor channels")
    a=np.stack([np.asarray(im.resize((w,h),Image.Resampling(cfg.get("resample",3))),dtype=np.float32) for im in images])
    a=(a*np.float32(cfg.get("rescale_factor",1/255))-mean)/std
    return np.ascontiguousarray(a.transpose(0,3,1,2))
def benchmark(mid,out,cache):
    images=[render(i,v) for v in range(4) for i in range(N)]
    fixture=out/"fixture";fixture.mkdir()
    manifest=[]
    for j,im in enumerate(images):
        v,i=divmod(j,N); file=fixture/f"{v}-{i}.png";im.save(file)
        manifest.append({"file":file.name,"identity":i,"shape":SHAPES[i//3],"color":i%3,"variant":v,"sha256":sha(file)})
    dump(out/"fixture.json",manifest)
    identity=None; load_ms=download_ms=0
    if mid=="deterministic":
        def run(ims): return norm(np.stack([hand(x) for x in ims]))
    else:
        model=next(x for x in json.loads((HERE/"candidates.json").read_text())["models"] if x["id"]==mid)
        weight,cfg,identity,download_ms=get_model(model,cache,out)
        opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=1
        t=time.perf_counter(); session=ort.InferenceSession(weight,sess_options=opts,providers=["CPUExecutionProvider"]);load_ms=(time.perf_counter()-t)*1000
        inputs=session.get_inputs(); outputs=session.get_outputs()
        dump(out/"graph.json",{"inputs":[{"name":x.name,"shape":x.shape,"type":x.type} for x in inputs],"outputs":[{"name":x.name,"shape":x.shape,"type":x.type} for x in outputs],"providers":session.get_providers()})
        require(len(inputs)==1 and inputs[0].name=="pixel_values" and inputs[0].type=="tensor(float)","unsupported graph inputs")
        names=[x.name for x in outputs]
        # SigLIP exports vary: accept only explicit pooled image feature output.
        choices=[model["output"]]+(["image_embeds","pooler_output"] if mid=="siglip2" else [])
        selected=next((x for x in choices if x in names),None)
        require(selected is not None,"expected explicit embedding/logits output unavailable: "+str(names))
        def run(ims):
            x=preprocess(ims,cfg)
            return norm(session.run([selected],{"pixel_values":x})[0])
    t=time.perf_counter(); first=run(images[:1]); first_ms=(time.perf_counter()-t)*1000
    warm=[]
    for _ in range(5):
        t=time.perf_counter(); emb=run(images[:1]); warm.append((time.perf_counter()-t)*1000)
        require(np.allclose(emb,first,rtol=1e-4,atol=1e-5),"inference not repeatable")
    t=time.perf_counter()
    vectors=np.concatenate([run(images[i:i+1]) for i in range(len(images))])
    all_ms=(time.perf_counter()-t)*1000
    require(vectors.shape[0]==48,"vector count")
    sim=vectors[N:]@vectors[:N].T
    require(np.isfinite(sim).all(),"nonfinite similarity")
    query=np.arange(len(sim))%N
    order=np.argsort(-sim,axis=1,kind="stable")
    rank=np.argmax(order==query[:,None],axis=1)+1
    shape=order[:,0]//3==query//3
    color=order[:,0]%3==query%3
    # Mean positive-minus-hardest-negative score; no threshold calibration.
    masked=sim.copy();masked[np.arange(len(sim)),query]=-np.inf
    margin=sim[np.arange(len(sim)),query]-masked.max(1)
    rows=[{"query":manifest[N+i]["file"],"correct":int(query[i]),"ranking":order[i].tolist(),"scores":sim[i].tolist(),"rank":int(rank[i]),"margin":float(margin[i])} for i in range(len(sim))]
    dump(out/"rankings.json",rows)
    np.save(out/"embeddings.npy",vectors,allow_pickle=False)
    summary={"id":mid,"status":"PASS_EXECUTION","query_count":len(sim),"gallery_count":N,"dimension":vectors.shape[1],"identity_recall_at_1":float(np.mean(rank==1)),"identity_recall_at_3":float(np.mean(rank<=3)),"mrr":float(np.mean(1/rank)),"shape_recall_at_1":float(shape.mean()),"color_recall_at_1":float(color.mean()),"mean_hard_negative_margin":float(margin.mean()),"by_variant_recall_at_1":[float(np.mean(rank[i:i+N]==1)) for i in range(0,len(rank),N)],"download_ms":download_ms,"load_ms":load_ms,"first_ms":first_ms,"warm_single_median_ms":float(np.median(warm)),"all_48_ms":all_ms,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"embedding_sha256":sha(out/"embeddings.npy"),"fixture_manifest_sha256":sha(out/"fixture.json"),"scope":"synthetic geometry; not real-world semantic or physical validation"}
    dump(out/"result.json",summary); print("VISUAL_RESULT "+json.dumps(summary,sort_keys=True),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("model");p.add_argument("--output",required=True);p.add_argument("--cache",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    benchmark(a.model,out,a.cache)
