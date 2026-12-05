"""CPU experiment: constrained finite inverse rendering vs pretrained diffusion proposals."""
import argparse,hashlib,json,resource,time
from pathlib import Path
import numpy as np
from fixture import fixture,cases,admissible,save,dump,sha_bytes

REPO="google/ddpm-cifar10-32"
REV="f77b74ade923236dca60b4a3d8d8a15432d61a35"
WEIGHT="diffusion_pytorch_model.safetensors"
SHA="1558dbe3fb093b0857d473e376b711eeda1b186c557be5e85b3a56300cd49f0f"
STEPS=32
def require(c,m):
    if not c:raise ValueError(m)
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b)
    return h.hexdigest()
def metrics(im,obs,mask,admitted):
    require(im.shape==(32,32,3) and im.dtype==np.uint8,"invalid output raster")
    e=np.abs(im.astype(np.float32)-obs.astype(np.float32))
    a=np.abs(admitted.astype(np.float32)-im.astype(np.float32))
    dist=a.mean(axis=(1,2,3))
    return {"known_mae":float(e[mask].mean()),"known_pixel_violations":int(np.any(e[mask]!=0,axis=-1).sum()),"hidden_truth_mae":float(e[~mask].mean()),"nearest_admissible_mae":float(dist.min()),"nearest_admissible_index":int(dist.argmin()),"grammar_valid":bool(np.any(dist==0)),"pixel_sha256":sha_bytes(im.tobytes())}
def save_checked(path,im):
    from PIL import Image
    save(path,im)
    decoded=np.asarray(Image.open(path).convert("RGB"))
    require(np.array_equal(im,decoded),"PNG roundtrip mismatch")
    return sha(path)
def exact(out,images):
    rows=[]
    for name,obs,mask in cases():
        t=time.perf_counter();ids=admissible(images,obs,mask);ms=(time.perf_counter()-t)*1000
        candidates=[]
        for i in ids:
            im=images[i];p=out/f"{name}-candidate-{i}.png"
            candidates.append({"id":int(i),"png_sha256":save_checked(p,im),**metrics(im,obs,mask,images[ids])})
        rows.append({"case":name,"status":"UNSAT_IN_GRAMMAR" if not len(ids) else "UNIQUE_IN_GRAMMAR" if len(ids)==1 else "AMBIGUOUS_IN_GRAMMAR","candidate_ids":ids.tolist(),"elapsed_ms":ms,"candidates":candidates})
    return {"rows":rows}
def load_model(cache,out):
    import torch
    from diffusers import UNet2DModel,DDIMScheduler
    from safetensors.torch import load_file
    from huggingface_hub import HfApi,hf_hub_download
    t=time.perf_counter()
    info=HfApi().model_info(REPO,revision=REV,files_metadata=True)
    require(info.sha==REV,"revision mismatch")
    siblings={x.rfilename:x for x in info.siblings}
    meta=info.card_data.to_dict() if info.card_data else {}
    require(meta.get("license")=="apache-2.0","unexpected card license")
    paths={};locks={}
    for name in (WEIGHT,"config.json","scheduler_config.json","README.md"):
        s=siblings[name]
        if name==WEIGHT:require(s.lfs and s.lfs.sha256==SHA and 0<s.size<200_000_000,"weight LFS mismatch")
        p=Path(hf_hub_download(REPO,name,revision=REV,cache_dir=cache))
        digest=sha(p);size=p.stat().st_size
        require(size==s.size,"file size mismatch")
        if name==WEIGHT:require(digest==SHA,"downloaded weight mismatch")
        elif s.blob_id:
            raw=p.read_bytes();require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==s.blob_id,"support blob mismatch")
        else:raise ValueError("missing support identity")
        paths[name]=p;locks[name]={"sha256":digest,"bytes":size}
    dl=(time.perf_counter()-t)*1000
    identity={"repository":REPO,"revision":REV,"declared_license":meta.get("license"),"files":locks,"redistribution":"hold; checkpoint and output-specific terms review before deployment","device":"cpu","scheduler":"DDIM deterministic eta=0","steps":STEPS}
    dump(out/"identity.json",identity);print("GEN_IDENTITY "+json.dumps(identity),flush=True)
    t=time.perf_counter()
    cfg=json.loads(paths["config.json"].read_text());scfg=json.loads(paths["scheduler_config.json"].read_text())
    model=UNet2DModel.from_config(cfg)
    # The pinned early Diffusers checkpoint predates current Attention names.
    # Only rename explicitly identified legacy keys; never drop, initialize or
    # silently reshape weights. Compare the entire mapped state to the model.
    state=load_file(str(paths[WEIGHT]),device="cpu")
    expected=model.state_dict()
    rename={"query":"to_q","key":"to_k","value":"to_v","proj_attn":"to_out.0"}
    mapped={};moves=[]
    for k,v in state.items():
        target=k
        parts=k.split(".")
        if k not in expected and len(parts)>=4 and parts[-2] in rename and "attentions" in parts and parts[-1] in ("weight","bias"):
            target=".".join(parts[:-2]+[rename[parts[-2]],parts[-1]])
            require(target in expected,"legacy key has no target: "+k)
            moves.append({"from":k,"to":target,"shape":list(v.shape)})
        require(target not in mapped,"duplicate mapped key: "+target)
        require(target in expected,"unexpected checkpoint tensor: "+target)
        require(v.shape==expected[target].shape,"shape mismatch: "+target)
        require(v.dtype==expected[target].dtype,"dtype mismatch: "+target)
        mapped[target]=v
    require(len(moves)==48,"unexpected legacy mapping count")
    require(set(mapped)==set(expected),"mapped tensor coverage incomplete")
    receipt={"renamed_count":len(moves),"tensor_count":len(mapped),"missing":0,"unexpected":0,"strict":True,"moves":moves}
    model.load_state_dict(mapped,strict=True)
    dump(out/"checkpoint-mapping.json",receipt)
    print("GEN_MAPPING "+json.dumps({k:v for k,v in receipt.items() if k!="moves"}),flush=True)
    del mapped,state,expected
    model.eval().to("cpu");torch.set_num_threads(2)
    require(sum(p.numel() for p in model.parameters())>1_000_000,"unexpected model")
    return model,scfg,dl,(time.perf_counter()-t)*1000
def sample(model,scfg,noise,obs,mask,guided):
    import torch
    from diffusers import DDIMScheduler
    scheduler=DDIMScheduler.from_config(scfg);scheduler.set_timesteps(STEPS,device="cpu")
    x=noise.clone()
    target=torch.from_numpy(obs.astype(np.float32).transpose(2,0,1)[None]/127.5-1)
    known=torch.from_numpy(mask[None,None])
    t0=time.perf_counter()
    with torch.inference_mode():
        for j,t in enumerate(scheduler.timesteps):
            if guided:
                # Known pixels follow a fixed forward-noise trajectory at each timestep.
                noisy=scheduler.add_noise(target,noise,t.reshape(1))
                x=torch.where(known,noisy,x)
            pred=model(x,t).sample
            require(torch.isfinite(pred).all().item(),"nonfinite model prediction")
            x=scheduler.step(pred,t,x,eta=0.0).prev_sample
        require(torch.isfinite(x).all().item(),"nonfinite image")
    elapsed=(time.perf_counter()-t0)*1000
    raw=np.rint((x.clamp(-1,1)[0].permute(1,2,0).numpy()+1)*127.5).astype(np.uint8)
    projected=np.where(mask[...,None],obs,raw).astype(np.uint8)
    return raw,projected,elapsed
def neural(out,images,seed,cache):
    import torch
    model,scfg,download_ms,load_ms=load_model(cache,out)
    noise=torch.randn((1,3,32,32),generator=torch.Generator(device="cpu").manual_seed(seed))
    rows=[]
    for name,obs,mask in cases():
        ids=admissible(images,obs,mask)
        if not len(ids):
            rows.append({"case":name,"status":"REJECTED_UNSAT_IN_GRAMMAR","model_calls":0})
            continue
        for guided in (False,True):
            label="guided" if guided else "unconditional"
            raw,projected,ms=sample(model,scfg,noise,obs,mask,guided)
            rawm=metrics(raw,obs,mask,images[ids]);proj=metrics(projected,obs,mask,images[ids])
            require(proj["known_pixel_violations"]==0 and proj["known_mae"]==0,"hard pixel projection failed")
            require(np.array_equal(raw[~mask],projected[~mask]),"projection altered unknown pixels")
            rawm["png_sha256"]=save_checked(out/f"{name}-{label}-raw.png",raw)
            proj["png_sha256"]=save_checked(out/f"{name}-{label}-projected.png",projected)
            rows.append({"case":name,"mode":label,"model_calls":STEPS,"elapsed_ms":ms,"raw":rawm,"projected":proj,"nearest_candidate_id":int(ids[proj["nearest_admissible_index"]]),"disposition":"admitted_exact_grammar" if proj["grammar_valid"] else "unverified_generated_proposal"})
    return {"rows":rows,"download_ms":download_ms,"load_ms":load_ms}
def main():
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=["exact","diffusion"],required=True);p.add_argument("--seed",type=int,default=17);p.add_argument("--output",required=True);p.add_argument("--cache",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    m,key,states,images=fixture(out)
    result=exact(out,images) if a.mode=="exact" else neural(out,images,a.seed,a.cache)
    result.update({"status":"PASS_EXECUTION","mode":a.mode,"seed":a.seed,"fixture_sha256":key,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    dump(out/"result.json",result);print("GEN_RESULT "+json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":main()
