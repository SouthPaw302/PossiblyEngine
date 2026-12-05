"""CPU-only comparison: deterministic reference or locked autoregressive ONNX graph."""
import argparse, hashlib, json, math, re, resource, time
from fractions import Fraction
from pathlib import Path
import numpy as np
from fixture import cases,fixture_hash,write_fixture

HERE=Path(__file__).parent
def require(c,m):
    if not c: raise ValueError(m)
def dump(path,o):
    path.write_text(json.dumps(o,indent=2,sort_keys=True)+"\n")
def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()
def solve(row):
    import sympy as sp
    import z3
    from scipy.optimize import least_squares
    p=row["params"];g=row["group"]
    if g=="rational": return str(sp.Rational(p[0],p[1])+sp.Rational(p[2],p[3]))
    if g=="linear":
        x=sp.Symbol("x");return str(sp.solve(p[0]*x+p[1]-p[2],x)[0])
    if g=="constraint":
        n,k=p;x=z3.Int("x");s=z3.Solver();s.add(x>=-6,x<=6,x*x==n*n)
        if k: s.add(x>0)
        if k==2: s.add(x<0)
        if s.check()==z3.unsat:return "NONE"
        require(s.check()==z3.sat,"unknown constraints")
        v=s.model()[x].as_long();s.add(x!=v)
        state=s.check();require(state in (z3.sat,z3.unsat),"unknown uniqueness")
        return "MULTIPLE" if state==z3.sat else str(v)
    if g=="probability":
        r,b=p;return str(sp.Rational(math.comb(r,2),math.comb(r+b,2)))
    if g=="geometry":return str(int(np.dot(np.array(p[0])-p[1],np.array(p[0])-p[1])))
    if g=="least_squares":
        fit=least_squares(lambda x:x[0]-np.array(p,dtype=float),[0.])
        result=sp.Rational(sum(p),len(p));require(fit.success and abs(fit.x[0]-float(result))<1e-5,"numerical reference disagreement")
        return str(result)
    raise ValueError(g)
def parse(text):
    # Never extract arbitrary intermediate numbers. Only final line / bare single answer.
    lines=[x.strip() for x in text.strip().splitlines() if x.strip()]
    if not lines:return None
    matches=re.findall(r"(?im)^\s*FINAL\s*:\s*([^\n]+)",text)
    if matches: val=matches[-1].strip()
    elif len(lines)==1:val=lines[0]
    else:return None
    val=val.strip().rstrip(".").strip()
    if val in ("NONE","MULTIPLE"):return val
    if not re.fullmatch(r"[+-]?\d+(?:/\d+|\.\d+)?",val):return None
    try:return str(Fraction(val))
    except (ValueError,ZeroDivisionError):return None

class Decoder:
    def __init__(self,role,cache,out):
        import onnxruntime as ort
        from huggingface_hub import HfApi,hf_hub_download
        from tokenizers import Tokenizer
        self.role=role
        reg=json.loads((HERE.parent/"models/registry.json").read_text())
        rec=next(x for x in reg["models"] if x["role"]==role)
        api=HfApi();info=api.model_info(rec["repository"],revision=rec["revision"],files_metadata=True)
        require(info.sha==rec["revision"],"revision mismatch")
        siblings={s.rfilename:s for s in info.siblings}
        t=time.perf_counter(); paths={}; identities={}
        for name in ("onnx/model_q4.onnx","config.json","tokenizer.json","tokenizer_config.json","generation_config.json"):
            s=siblings.get(name);require(s is not None,"missing "+name)
            expected=rec["artifacts"].get(name)
            if name.endswith(".onnx"):
                require(expected and s.lfs and s.lfs.sha256==expected["sha256"] and s.size==expected["bytes"],"LFS metadata mismatch")
            p=Path(hf_hub_download(rec["repository"],name,revision=rec["revision"],cache_dir=cache))
            digest=sha(p);size=p.stat().st_size
            if expected:require(digest==expected["sha256"] and size==expected["bytes"],"registry mismatch "+name)
            elif s.blob_id:
                raw=p.read_bytes();require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==s.blob_id,"support blob mismatch")
            else:raise ValueError("no support identity "+name)
            paths[name]=p;identities[name]={"sha256":digest,"bytes":size}
        self.download_ms=(time.perf_counter()-t)*1000
        card=info.card_data.to_dict() if info.card_data else {}
        identity={"role":role,"repo":rec["repository"],"revision":rec["revision"],"files":identities,"declared_license":card.get("license"),"redistribution":"hold","conversion_base_revision":"not independently established"}
        dump(out/"identity.json",identity);print("MATH_IDENTITY "+json.dumps(identity),flush=True)
        t=time.perf_counter()
        self.cfg=json.loads(paths["config.json"].read_text())
        self.tok=Tokenizer.from_file(str(paths["tokenizer.json"]))
        tc=json.loads(paths["tokenizer_config.json"].read_text());gc=json.loads(paths["generation_config.json"].read_text())
        self.stop=set()
        for obj in (self.cfg,gc):
            v=obj.get("eos_token_id",[])
            if isinstance(v,int):v=[v]
            self.stop.update(v or [])
        for token in ("<|im_end|>","<|endoftext|>"):
            i=self.tok.token_to_id(token)
            if i is not None:self.stop.add(i)
        require(self.stop,"missing stop token")
        opt=ort.SessionOptions();opt.intra_op_num_threads=2;opt.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(paths["onnx/model_q4.onnx"]),sess_options=opt,providers=["CPUExecutionProvider"])
        self.ins=self.session.get_inputs();self.outs=self.session.get_outputs()
        self.names=[x.name for x in self.outs]
        dump(out/"graph.json",{"inputs":[{"name":x.name,"shape":x.shape,"type":x.type} for x in self.ins],"outputs":[{"name":x.name,"shape":x.shape,"type":x.type} for x in self.outs],"providers":self.session.get_providers()})
        require("logits" in self.names,"missing logits")
        self.past=[x for x in self.ins if x.name.startswith("past_key_values.")]
        require(self.past,"KV-cache graph required")
        self.present={}
        for p in self.past:
            suffix=p.name.removeprefix("past_key_values.")
            name="present."+suffix
            require(name in self.names,"missing KV output "+name)
            self.present[p.name]=name
        self.load_ms=(time.perf_counter()-t)*1000
    def prompt(self,question):
        # Both inherited Qwen models use ChatML. Use identical instructions.
        return "<|im_start|>system\nYou are a math assistant. Give a concise calculation if necessary, then a separate final line FINAL: followed by only the exact number, fraction, NONE or MULTIPLE. Never guess when constraints do not give a unique value.<|im_end|>\n<|im_start|>user\n"+question+"<|im_end|>\n<|im_start|>assistant\n"
    def run(self,question,max_new=80):
        ids=self.tok.encode(self.prompt(question),add_special_tokens=False).ids
        require(0<len(ids)<256,"prompt length")
        generated=[];past={}
        for p in self.past:
            sh=p.shape;require(len(sh)==4,"unexpected KV rank")
            heads=sh[1] if isinstance(sh[1],int) else self.cfg["num_key_value_heads"]
            dim=sh[3] if isinstance(sh[3],int) else self.cfg["hidden_size"]//self.cfg["num_attention_heads"]
            typ={"tensor(float)":np.float32,"tensor(float16)":np.float16}.get(p.type)
            require(typ is not None,"unsupported KV dtype")
            past[p.name]=np.zeros((1,heads,0,dim),dtype=typ)
        ended=False; t=time.perf_counter()
        for i in range(max_new):
            current=ids if i==0 else generated[-1:]
            offset=0 if i==0 else len(ids)+len(generated)-1
            feed={}
            for x in self.ins:
                name=x.name
                if name in past:feed[name]=past[name]
                elif name=="input_ids":feed[name]=np.asarray([current],dtype=np.int64)
                elif name=="attention_mask":feed[name]=np.ones((1,offset+len(current)),dtype=np.int64)
                elif name=="position_ids":feed[name]=np.arange(offset,offset+len(current),dtype=np.int64)[None,:]
                elif name=="cache_position":feed[name]=np.arange(offset,offset+len(current),dtype=np.int64)
                elif name=="use_cache_branch":feed[name]=np.array([i>0],dtype=bool)
                else:raise ValueError("unsupported graph input "+name)
            values=self.session.run(None,feed);result=dict(zip(self.names,values))
            logits=result["logits"][0,-1];require(np.isfinite(logits).all(),"nonfinite logits")
            token=int(np.argmax(logits))
            if token in self.stop:ended=True;break
            generated.append(token)
            past={k:result[v] for k,v in self.present.items()}
            # End only on EOS or fixed token budget, never score an unfinished guessed answer.
        elapsed=(time.perf_counter()-t)*1000
        return self.tok.decode(generated,skip_special_tokens=True),len(generated),elapsed,ended

def main():
    p=argparse.ArgumentParser();p.add_argument("--role",required=True,choices=["exact","math","coding"]);p.add_argument("--shard",type=int,default=0);p.add_argument("--max-new",type=int,default=512);p.add_argument("--output",required=True);p.add_argument("--cache",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    fixture=write_fixture(out/"fixture.json");key=fixture_hash(fixture)
    rows=fixture if a.role=="exact" else [r for i,r in enumerate(fixture) if (i//6)%4==a.shard]
    model=None if a.role=="exact" else Decoder(a.role,a.cache,out)
    records=[]
    for r in rows:
        if model is None:
            t=time.perf_counter();response=solve(r);elapsed=(time.perf_counter()-t)*1000;tokens=0;ended=True;answer=response
            require(answer==r["truth"],"independent reference disagreement "+r["id"])
        else:
            response,tokens,elapsed,ended=model.run(r["prompt"],max_new=a.max_new);answer=parse(response)
        ok=answer==r["truth"]
        item={"id":r["id"],"group":r["group"],"expected":r["truth"],"response":response,"parsed":answer,"correct":ok,"elapsed_ms":elapsed,"generated_tokens":tokens,"eos":ended}
        records.append(item);print("MATH_CASE "+json.dumps(item,sort_keys=True),flush=True)
    summary={"status":"PASS_EXECUTION","role":a.role,"shard":a.shard,"max_new":a.max_new,"fixture_sha256":key,"cases":len(records),"correct":sum(r["correct"] for r in records),"parse_failures":sum(r["parsed"] is None for r in records),"budget_exhausted":sum(not r["eos"] for r in records),"median_ms":float(np.median([r["elapsed_ms"] for r in records])),"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"download_ms":model.download_ms if model else 0,"load_ms":model.load_ms if model else 0,"records":records}
    dump(out/"result.json",summary);print("MATH_RESULT "+json.dumps({k:v for k,v in summary.items() if k!="records"}),flush=True)
if __name__=="__main__":main()
