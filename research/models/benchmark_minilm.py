import json,time,hashlib,urllib.request,resource
from pathlib import Path
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer
root=Path(__file__).parent
record=next(x for x in json.loads((root/"registry.json").read_text())["models"] if x["role"]=="embedding")
cache=Path("out/model-cache");cache.mkdir(parents=True,exist_ok=True)
def download(name,dest,limit):
 url=f'https://huggingface.co/{record["repository"]}/resolve/{record["revision"]}/{name}'
 with urllib.request.urlopen(url,timeout=60) as response:
  raw=response.read(limit+1)
 if len(raw)>limit:raise ValueError("oversize")
 dest.write_bytes(raw)
 return raw
artifact="onnx/model_quantized.onnx"; expected=record["artifacts"][artifact]
t=time.perf_counter()
raw=download(artifact,cache/"model.onnx",expected["bytes"])
assert len(raw)==expected["bytes"] and hashlib.sha256(raw).hexdigest()==expected["sha256"]
del raw
download("tokenizer.json",cache/"tokenizer.json",5_000_000)
download_ms=(time.perf_counter()-t)*1000
t=time.perf_counter()
tok=Tokenizer.from_file(str(cache/"tokenizer.json"))
tok.enable_padding();tok.enable_truncation(max_length=128)
session=ort.InferenceSession(str(cache/"model.onnx"),providers=["CPUExecutionProvider"])
load_ms=(time.perf_counter()-t)*1000
texts=["A star's distance is estimated from stellar parallax.","Astronomers infer distance using the apparent shift in a star's position.","Bake chocolate cookies for ten minutes."]
def run():
 enc=tok.encode_batch(texts)
 arr={"input_ids":np.array([v.ids for v in enc],dtype=np.int64),"attention_mask":np.array([v.attention_mask for v in enc],dtype=np.int64),"token_type_ids":np.array([v.type_ids for v in enc],dtype=np.int64)}
 result=session.run(None,{x.name:arr[x.name] for x in session.get_inputs()})[0]
 assert result.ndim==3
 mask=arr["attention_mask"][...,None]
 pooled=(result*mask).sum(1)/mask.sum(1)
 return pooled/np.linalg.norm(pooled,axis=1,keepdims=True)
t=time.perf_counter();emb=run();first_ms=(time.perf_counter()-t)*1000
warm=[]
for _ in range(10):
 t=time.perf_counter();run();warm.append((time.perf_counter()-t)*1000)
positive=float(emb[0]@emb[1]);negative=float(emb[0]@emb[2])
assert emb.shape==(3,384) and positive>negative
print(json.dumps({"role":"embedding","revision":record["revision"],"weight_sha256":expected["sha256"],"download_ms":download_ms,"load_ms":load_ms,"first_batch_ms":first_ms,"warm_batch_median_ms":float(np.median(warm)),"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"positive_similarity":positive,"negative_similarity":negative,"ranking_smoke_pass":True,"batch":3}))
