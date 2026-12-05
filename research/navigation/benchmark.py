"""Actual CPU image embeddings versus exact and verified partial navigation."""
import argparse,json,resource,time
from pathlib import Path
import numpy as np
from PIL import Image
import onnxruntime as ort
from research.visual import benchmark as visual
from research.generation.fixture import admissible
from research.navigation.fixture import cases,manifest,SIGMA

K=8
def require(c,m):
    if not c:raise ValueError(m)
def dump(path,d):path.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")
def posterior(images,r,ids):
    ids=np.asarray(ids,dtype=int)
    if not len(ids):return np.zeros(len(images),dtype=np.float64)
    residual=images[ids][:,r["soft"],:].astype(np.float64)-r["soft_obs"][r["soft"]]
    ll=-np.sum(residual**2,axis=(1,2))/(2*SIGMA**2)
    w=np.exp(ll-ll.max());p=np.zeros(len(images),dtype=np.float64);p[ids]=w/w.sum()
    return p
def exact(images,r):
    ids=admissible(images,r["obs"],r["hard"])
    return ids,posterior(images,r,ids)
def hybrid(images,r,rank):
    # Verify an ordered subset. An empty subset does not prove contradiction.
    proposed=np.asarray(rank[:K],dtype=int)
    local=admissible(images[proposed],r["obs"],r["hard"])
    ids=proposed[local]
    inspected=len(proposed);fallback=False
    if not len(ids):
        rest=np.asarray(rank[K:],dtype=int)
        other=admissible(images[rest],r["obs"],r["hard"])
        ids=rest[other]
        inspected+=len(rest);fallback=True
    status=("UNSAT_CERTIFIED" if not len(ids) else "COMPLETE_ENUMERATION") if fallback else "PARTIAL_VERIFIED"
    return ids,posterior(images,r,ids),inspected,fallback,status
def entropy(p):
    q=p[p>0];return float(-np.sum(q*np.log2(q))) if len(q) else None
def top(p):return int(np.argmax(p)) if p.sum()>0 else None
def eval_row(images,r,rank,scores,embedding_ms):
    t=time.perf_counter();ids,p=exact(images,r);exact_ms=(time.perf_counter()-t)*1000
    require(ids.tolist()==r["valid"],"independent exact oracle mismatch")
    t=time.perf_counter();h,hp,inspected,fallback,status=hybrid(images,r,rank);hybrid_ms=(time.perf_counter()-t)*1000
    require(set(h).issubset(set(ids)),"hybrid false admission")
    require(status!="UNSAT_CERTIFIED" or not len(ids),"false UNSAT")
    require(status!="COMPLETE_ENUMERATION" or set(h)==set(ids),"false completeness")
    require(status!="PARTIAL_VERIFIED" or inspected<len(images),"partial status mismatch")
    # A partial conditional posterior is explicitly not a global posterior.
    n=len(ids);n_h=len(h)
    truth=r["truth_id"];valid=set(ids.tolist())
    best=top(p);hbest=top(hp)
    sorted_scores=scores[rank]
    return {"id":r["id"],"stage":r["stage"],"truth_id":truth,"valid_ids":ids.tolist(),"exact":{"status":"UNSAT_CERTIFIED" if not n else "UNIQUE_CERTIFIED" if n==1 else "AMBIGUOUS_CERTIFIED","top":best,"truth_top1":None if not n else best==truth,"entropy_bits":entropy(p),"posterior":p.tolist(),"elapsed_ms":exact_ms,"inspected":len(images)},"neural":{"top":int(rank[0]),"valid_top1":int(rank[0]) in valid,"truth_top1":None if not n else int(rank[0])==truth,"valid_top8":int(sum(int(i) in valid for i in rank[:K])),"score_margin":float(sorted_scores[0]-sorted_scores[1]),"ranking":rank.tolist(),"scores":scores.tolist(),"elapsed_ms":embedding_ms,"status":"UNVERIFIED_RANKING"},"hybrid":{"status":status,"valid_ids":h.tolist(),"top":hbest,"truth_top1":None if not n else hbest==truth,"conditional_entropy_bits":entropy(hp),"conditional_posterior":hp.tolist(),"admissible_recall":n_h/n if n else None,"global_posterior_mass_covered":float(p[h].sum()) if n else None,"total_variation_from_full":float(.5*np.abs(p-hp).sum()) if n else None,"inspected":inspected,"fallback":fallback,"verification_ms":hybrid_ms,"end_to_end_ms":embedding_ms+hybrid_ms}}
def query_image(r):
    a=np.full(r["obs"].shape,127,dtype=np.uint8)
    a[r["soft"]]=np.clip(np.rint(r["soft_obs"][r["soft"]]),0,255).astype(np.uint8)
    a[r["hard"]]=r["obs"][r["hard"]]
    # Both routes see identical evidence; neural gets a raster with neutral fill,
    # not an explicit mask channel. No unobserved truth reaches the model.
    return Image.fromarray(a).resize((224,224),Image.Resampling.NEAREST)
def gallery_image(a):return Image.fromarray(a).resize((224,224),Image.Resampling.NEAREST)
def load(mid,out,cache):
    reg=json.loads((visual.HERE/"candidates.json").read_text())
    rec=next(x for x in reg["models"] if x["id"]==mid)
    # Reuse the exact Step 15 byte-verified identity, not a mutable new model.
    prior=json.loads((visual.HERE/"results.json").read_text())["model_identities"]
    lock=next(x for x in prior if x["repo"]==rec["repository"])
    rec={**rec,"sha256":lock["sha256"]}
    weight,cfg,identity,download_ms=visual.get_model(rec,cache,out)
    require(identity["processor_sha256"]==lock["processor_sha256"],"processor drift")
    if lock.get("pinned_readme_sha256"):require(identity["pinned_readme_sha256"]==lock["pinned_readme_sha256"],"card drift")
    opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=1
    t=time.perf_counter();session=ort.InferenceSession(weight,sess_options=opts,providers=["CPUExecutionProvider"]);load_ms=(time.perf_counter()-t)*1000
    ins=session.get_inputs();require(len(ins)==1 and ins[0].name=="pixel_values" and ins[0].type=="tensor(float)","unsupported graph")
    names=[x.name for x in session.get_outputs()]
    output=next((x for x in [rec["output"],"image_embeds","pooler_output"] if x in names),None)
    require(output is not None,"no explicit image embedding")
    def embed(im):
        v=visual.norm(session.run([output],{"pixel_values":visual.preprocess([im],cfg)})[0])
        require(v.shape[0]==1,"unexpected batch")
        return v[0]
    return embed,identity,download_ms,load_ms
def guards(images,rows):
    # Force adversarial order to exercise fallback independent of model quality.
    r=next(x for x in rows if x["stage"]==2)
    valid=r["valid"][0];rank=np.array([i for i in range(len(images)) if i!=valid]+[valid])
    ids,p,n,fb,s=hybrid(images,r,rank)
    require(fb and n==len(images) and ids.tolist()==[valid] and s=="COMPLETE_ENUMERATION","fallback lost unique solution")
    r=next(x for x in rows if x["stage"]==3)
    ids,p,n,fb,s=hybrid(images,r,rank)
    require(fb and n==len(images) and not len(ids) and s=="UNSAT_CERTIFIED","invalid contradiction")
    return 2
def main():
    p=argparse.ArgumentParser();p.add_argument("--model",choices=["clip","siglip2"],required=True);p.add_argument("--output",required=True);p.add_argument("--cache",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    states,images,rows=cases();m,key=manifest(states,images,rows);dump(out/"fixture.json",m)
    checks=guards(images,rows)
    embed,identity,download_ms,load_ms=load(a.model,out,a.cache)
    t=time.perf_counter();gallery=np.stack([embed(gallery_image(im)) for im in images]);index_ms=(time.perf_counter()-t)*1000
    np.save(out/"gallery.npy",gallery,allow_pickle=False)
    results=[]
    for r in rows:
        im=query_image(r);im.save(out/(r["id"]+"-query.png"))
        t=time.perf_counter();v=embed(im);scores=gallery@v;rank=np.argsort(-scores,kind="stable");elapsed=(time.perf_counter()-t)*1000
        item=eval_row(images,r,rank,scores,elapsed);results.append(item)
        print("NAV_CASE "+json.dumps({k:v for k,v in item.items() if k not in ("exact","neural","hybrid")}|{"exact_top":item["exact"]["top"],"neural_top":item["neural"]["top"],"hybrid_top":item["hybrid"]["top"],"hybrid_status":item["hybrid"]["status"],"hybrid_mass":item["hybrid"]["global_posterior_mass_covered"]}),flush=True)
    # Repeat one inference to detect accidental nondeterministic ranking.
    first=query_image(rows[0]);require(np.allclose(embed(first),embed(first),atol=1e-5,rtol=1e-4),"unstable embedding")
    result={"status":"PASS_EXECUTION","model":a.model,"fixture_sha256":key,"queries":len(rows),"gallery":len(images),"k":K,"adversarial_guard_checks":checks,"download_ms":download_ms,"load_ms":load_ms,"index_ms":index_ms,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"identity":identity,"rows":results}
    dump(out/"result.json",result)
    print("NAV_RESULT "+json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":main()
