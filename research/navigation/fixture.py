"""Step 18: reuse the finite image grammar; fixed new observation sequences."""
import hashlib,json
from pathlib import Path
import numpy as np
from research.generation.fixture import universe
SIGMA=35.0
SEED=30218
TRIAL_IDS=(1,8,14,19,25,32)
def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def cases():
    states,images=universe()
    y,x=np.indices(images.shape[1:3])
    stages=[np.zeros_like(x,dtype=bool),x<16,(x<16)|((x%2==0)&(y%2==0)),(x<16)|((x%2==0)&(y%2==0))]
    result=[]
    for trial,idx in enumerate(TRIAL_IDS):
        rng=np.random.default_rng(SEED+trial)
        truth=images[idx]
        # Same soft evidence across the sequence. Overlapping hard pixels are
        # removed from the soft score to avoid counting one pixel twice.
        soft=np.zeros_like(x,dtype=bool)
        soft.flat[rng.choice(soft.size,size=24,replace=False)]=True
        noisy=truth.astype(np.float64)+rng.normal(0,SIGMA,truth.shape)
        for stage,hard in enumerate(stages):
            obs=np.where(hard[...,None],truth,0).astype(np.uint8)
            if stage==3:obs[0,0]=255
            sm=soft&~hard
            so=np.where(sm[...,None],noisy,0.)
            # Independent scalar enumeration of the hard constraints.
            valid=[i for i,a in enumerate(images) if all(tuple(a[yy,xx])==tuple(obs[yy,xx]) for yy,xx in zip(*np.where(hard)))]
            assert len(valid)==[36,3,1,0][stage],(trial,stage,valid)
            assert (idx in valid)==(stage!=3)
            result.append({"id":f"{trial}-{stage}","trial":trial,"stage":stage,"truth_id":idx,"hard":hard.copy(),"obs":obs,"soft":sm,"soft_obs":so,"valid":valid})
    return states,images,result
def manifest(states,images,rows):
    d={"schema":"possibly.navigation-fixture.v1","seed":SEED,"sigma_rgb":SIGMA,"prior":"uniform over the finite grammar","frame":"synthetic-raster","units":"pixels / RGB levels","evidence_class":"synthetic_observation","states":[list(s) for s in states],"image_sha256":[digest(i) for i in images],"queries":[{**{k:r[k] for k in ("id","trial","stage","truth_id","valid")},"hard_count":int(r["hard"].sum()),"soft_count":int(r["soft"].sum()),**{k+"_sha256":digest(r[k]) for k in ("hard","obs","soft","soft_obs")}} for r in rows]}
    return d,hashlib.sha256(json.dumps(d,sort_keys=True,separators=(",",":")).encode()).hexdigest()
