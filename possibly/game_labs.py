"""Playable scientific experiments, reusing the qualified research fixtures."""
from __future__ import annotations
import base64,io,math
import numpy as np
from PIL import Image
from scipy.integrate import solve_ivp
from research.generation.fixture import admissible,sha_bytes
from research.navigation.fixture import cases,SIGMA
from possibly.catalogue import query
from possibly.contract import identity
from possibly.presentation import profile_for,marker_style
from possibly.terrain_surface import terrain_surface

def png(a):
    stream=io.BytesIO()
    Image.fromarray(a).save(stream,format="PNG")
    return "data:image/png;base64,"+base64.b64encode(stream.getvalue()).decode("ascii")

def image_experiment(trial,stage):
    states,images,rows=cases()
    r=rows[trial*4+stage]
    ids=admissible(images,r["obs"],r["hard"])
    if ids.tolist()!=r["valid"]:raise ValueError("Independent replay disagrees")
    weights=[]
    if len(ids):
        z=images[ids][:,r["soft"],:].astype(np.float64)-r["soft_obs"][r["soft"]]
        ll=-np.sum(z*z,axis=(1,2))/(2*SIGMA**2)
        w=np.exp(ll-ll.max());weights=(w/w.sum()).tolist()
    display=np.where(r["hard"][...,None],r["obs"],np.where(r["soft"][...,None],np.clip(r["soft_obs"],0,255),96)).astype(np.uint8)
    out={"trial":trial,"stage":stage,"admitted":len(ids),"complete":True,"universe":len(images),"known_pixels":int(r["hard"].sum()),"soft_pixels":int(r["soft"].sum()),"sigma":str(SIGMA),"observation":png(display),"candidates":[{"id":int(i),"weight":float(w),"image":png(images[i]),"sha256":sha_bytes(images[i].tobytes())} for i,w in zip(ids,weights)],"source":"research/navigation/fixture.py","interpretation":"Synthetic image grammar; conditional Gaussian likelihood, not reconstruction of an arbitrary photograph."}
    out["receipt_id"]=identity({k:v for k,v in out.items() if k not in ("observation","candidates")} | {"candidate_ids":ids.tolist(),"weights":[format(w,".17g") for w in weights]})
    return out

def orbit_experiment(eccentricity):
    # Step 5's normalized two-body DOP853 differential equation, extended to elliptic initial conditions.
    e=float(eccentricity)
    def derivative(t,y):
        r=y[:3]
        return np.r_[y[3:],-r/np.linalg.norm(r)**3]
    t=np.linspace(0,2*math.pi,181)
    initial=[1-e,0,0,0,math.sqrt((1+e)/(1-e)),0]
    sol=solve_ivp(derivative,(0,t[-1]),initial,t_eval=t,method="DOP853",rtol=1e-11,atol=1e-13)
    if not sol.success:raise ValueError("Orbit integration failed")
    r=sol.y[:3].T;v=sol.y[3:].T
    energy=.5*np.sum(v*v,axis=1)-1/np.linalg.norm(r,axis=1)
    angular=np.cross(r,v)[:,2]
    closure=float(np.linalg.norm(r[-1]-r[0]));drift=float(np.max(np.abs(energy-energy[0])))
    if closure>1e-6 or drift>1e-7:raise ValueError("Orbit validation failed")
    return {"eccentricity":e,"positions":r.round(10).tolist(),"times":t.tolist(),"energy_drift":drift,"angular_momentum_drift":float(np.max(np.abs(angular-angular[0]))),"closure_error":closure,"source":"research/external/compare.py","interpretation":"Normalized synthetic two-body orbit, test particle, no real ephemeris or multibody dynamics."}

def atlas_geometry(layer, candidate=0):
    rows=layer["rows"];cols=layer["columns"];points=[];intervals=[];sample=[]
    n=len(rows);step=max(1,math.ceil(n/512));indices=list(range(0,n,step))
    if candidate not in indices:indices=indices[:511]+[candidate]
    axes=None
    if all(k in cols for k in ("x","y","z")) and len({cols[k] for k in ("x","y","z")})==1:
        axes=("x","y","z");kind="cartesian"
    elif all(k in cols for k in ("lon","lat","height")):
        axes=("lon","lat","height");kind="geographic"
    elif all(k in cols for k in ("min_age","max_age")):
        kind="intervals"
        for i in indices:
            row=rows[i];a=row["values"]["min_age"];b=row["values"]["max_age"]
            if a is not None and b is not None:intervals.append({"label":row["label"],"min":float(a),"max":float(b)})
    else:kind="table"
    profile=profile_for(layer.get("key",""),kind)
    if axes:
        for i in range(n):
            row=rows[i]
            if all(row["values"][k] is not None for k in axes):sample.append((i,[float(row["values"][k]) for k in axes]))
        if sample:
            arr=np.asarray([v for _,v in sample]);lo=arr.min(axis=0);hi=arr.max(axis=0);span=hi-lo;center=(lo+hi)/2
            if kind=="cartesian":
                from .stellar_stream import TILE,SCALE
                normalized=arr*SCALE if TILE.fullmatch(layer.get("key","")) else (arr-center)*28/max(float(span.max()),1e-12)
            else:normalized=(arr-center)*np.asarray([32,32,8])/np.maximum(span,1e-12)
            shown=set(indices)
            for (i,_),p in zip(sample,normalized):
                if i in shown: points.append({"id":rows[i]["id"],"label":rows[i]["label"],"xyz":p.tolist(),"selected":i==candidate,"style":marker_style(profile,rows[i],cols)})
    lines=[]; display_axes=[]
    if kind=="table" and layer.get("key","").startswith("roman-") and cols.get("ra")==cols.get("dec")=="deg":
        from .scientific_geometry import angular_geometry
        points,lines,display_axes=angular_geometry(layer,indices,candidate)
        kind="angular";profile="stellar"
    elif kind in ("table","intervals"):
        from .scientific_geometry import numeric_geometry
        points,lines,display_axes=numeric_geometry(layer,indices,candidate)
        if kind=="table" and points:kind="plot"
    note=("Angular sky directions only; no radial distances." if kind=="angular" else "Numerical evidence visualization, not physical geometry." if kind in ("plot","intervals") else "Normalized display coordinates; geographic axes scaled independently, not metric terrain. No inferred bonds, fossil lifetimes or missing locations.")
    if layer.get("key","").startswith(("gaia-dr3-tile-","gaia-dr4-tile-")):note="Fixed ICRS display frame: 0.07 units per parsec. Estimated distances; no census or physical size claim."
    from .exploration import interpretation
    context=interpretation(layer,candidate) if "key" in layer else None
    return {"exploration":context,"kind":kind,"lines":lines,"display_axes":display_axes,"surface":terrain_surface(layer,candidate),"presentation_profile":profile,"presentation_note":"Illustrative lighting, marker size/color and artistic audio; not physical properties or observed conditions.","axes":axes,"points":points,"intervals":intervals,"displayed":len(points) or len(intervals),"rows":n,"selected_index":candidate,"selected":rows[candidate],"columns":cols,"title":layer["title"],"origin":layer["origin"],"source":layer["source"],"limitations":layer["limitations"],"interpretation":note}
