"""Explicit finite image-space grammar and observation constraints, not real observations."""
from itertools import product
import hashlib,json
import numpy as np
from PIL import Image
from pathlib import Path
N=32
BG=(24,32,48)
PALETTE=((232,79,62),(65,184,215))
RIGHT=((235,209,72),(123,216,115))
def sha_bytes(x):return hashlib.sha256(x).hexdigest()
def dump(p,x):Path(p).write_text(json.dumps(x,indent=2,sort_keys=True)+"\n")
def save(p,a):Image.fromarray(a.astype(np.uint8)).save(p)
def render(state):
    shape,col,cx,hidden=state
    y,x=np.ogrid[:N,:N];im=np.empty((N,N,3),dtype=np.uint8);im[:]=BG
    m=(x-cx)**2+(y-15)**2<=9 if shape==0 else (abs(x-cx)<=3)&(abs(y-15)<=3)
    im[m]=PALETTE[col]
    if hidden:im[(abs(x-24)<=3)&(abs(y-20)<=3)]=RIGHT[hidden-1]
    return im
def universe():
    states=list(product(range(2),range(2),(6,10,12),range(3)))
    return states,np.stack([render(s) for s in states])
def cases():
    y,x=np.indices((N,N))
    scene=render((0,1,10,2))
    sparse=(x%2==0)&(y%2==0)
    left=x<16
    invalid=scene.copy();invalid[0,0]=255
    return [("unique",scene,sparse),("ambiguous",scene,left),("inconsistent",invalid,sparse)]
def admissible(candidates,obs,mask):
    return np.flatnonzero(np.all(candidates[:,mask,:]==obs[mask,:],axis=(1,2)))
def fixture(out):
    states,images=universe();rows=[]
    for name,obs,mask in cases():
        ids=admissible(images,obs,mask)
        if len(ids)!={"unique":1,"ambiguous":3,"inconsistent":0}[name]:raise AssertionError((name,ids))
        known=np.where(mask[...,None],obs,0).astype(np.uint8)
        save(out/(name+"-observation.png"),known)
        save(out/(name+"-mask.png"),mask.astype(np.uint8)*255)
        rows.append({"id":name,"known_pixels":int(mask.sum()),"observation_sha256":sha_bytes(known.tobytes()),"mask_sha256":sha_bytes(mask.tobytes()),"admissible_ids":ids.tolist()})
    manifest={"schema":"possibly.image-constraints.v1","frame":"synthetic-raster","units":"pixel","evidence_class":"synthetic_observation","grammar":"finite 2 shapes x 2 colors x 3 positions x 3 hidden states","states":[list(s) for s in states],"candidate_hashes":[sha_bytes(a.tobytes()) for a in images],"cases":rows}
    h=sha_bytes(json.dumps(manifest,sort_keys=True,separators=(",",":")).encode())
    dump(out/"fixture.json",manifest)
    return manifest,h,states,images
