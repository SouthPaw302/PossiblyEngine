"""Finite forward models + native exact/posterior solver, not universal inverse physics."""
from decimal import Decimal
from itertools import product
from collections import defaultdict
from math import log2,cos,sin,pi
from pathlib import Path
import tempfile
from .contract import canonical,hash_bytes,identity,envelope,check,decimal,utc
from .store import Store
from .solver import method,solve,save_receipt
from .navigator import T0
MODELS={
 "stellar":("Stellar distance alternatives",{"distance":"pc","parallax":"mas"},("parallax",),"Synthetic radial distance grid; parallax = 1000/d. Direction fixed; no stellar luminosity inferred."),
 "planet":("Orbital alternatives",{"axis":"AU","offset":"AU","periapsis":"AU","apoapsis":"AU"},("periapsis","apoapsis"),"Synthetic Kepler ellipse geometry; axis and eccentricity sampled, orientation fixed, phase unknown."),
 "earth":("Terrain reconstruction",{"base":"m","east":"m","north":"m","center":"m","east_probe":"m","north_probe":"m","far_probe":"m"},("center","east_probe","north_probe","far_probe"),"Synthetic affine terrain family on a bounded square; unobserved terrain outside family remains unknown."),
 "life":("Fossil age alternatives",{"age":"Ma","older_bound":"Ma","younger_bound":"Ma"},("older_bound","younger_bound"),"Synthetic dating experiment: an age is bracketed by younger and older dated horizons; not species lifespan."),
 "molecule":("Molecular distance alternatives",{"x":"angstrom","y":"angstrom","z":"angstrom","range_a2":"1","range_b2":"1","range_c2":"1"},("range_a2","range_b2","range_c2"),"Synthetic fourth atom from three coplanar squared-distance readings (numerical values in Å²); mirror alternatives survive without noncoplanar evidence."),
 "artifact":("Single-view depth alternatives",{"width":"m","height":"m","depth":"m","front_width":"m","front_height":"m","side_width":"m"},("front_width","front_height","side_width"),"Synthetic rectangular-solid family, orthographic front/side projections; not material or historical identity."),
 "math":("Squared-distance possibilities",{"x":"1","y":"1","norm2":"1","sum":"1"},("norm2","sum","x"),"Exact bounded integer lattice; norm²=x²+y² and sum=x+y.")
}
def fmt(x):
    d=Decimal(x)
    if not d:return "0"
    s=format(d,"f")
    return s.rstrip("0").rstrip(".") if "." in s else s
def forward(model):
    if model=="stellar":
        for d in (10,20,25,40,50,100,125,200,250,400):
            yield dict(distance=d,parallax=Decimal(1000)/Decimal(d))
    elif model=="planet":
        for a,o in product(range(1,5),(Decimal("0"),Decimal("0.5"),Decimal("1"))):
            if o<a:yield dict(axis=a,offset=o,periapsis=a-o,apoapsis=a+o)
    elif model=="earth":
        for b,e,n in product((0,10,20),(-2,0,2),(-2,0,2)):
            yield dict(base=b,east=e,north=n,center=b,east_probe=b+e,north_probe=b+n,far_probe=b+e+n)
    elif model=="life":
        for young,old in ((90,100),(90,110),(100,110),(100,120)):
            for age in range(young,old+1,5):yield dict(age=age,older_bound=old,younger_bound=young)
    elif model=="molecule":
        for x,y,z in product(range(-2,3),range(-2,3),range(-2,3)):
            yield dict(x=x,y=y,z=z,range_a2=x*x+y*y+z*z,range_b2=(x-2)**2+y*y+z*z,range_c2=x*x+(y-2)**2+z*z)
    elif model=="artifact":
        for w,h,d in product((1,2,3),(1,2,3),(1,2,3,4)):
            yield dict(width=w,height=h,depth=d,front_width=w,front_height=h,side_width=d)
    elif model=="math":
        for x,y in product(range(-4,5),repeat=2):yield dict(x=x,y=y,norm2=x*x+y*y,sum=x+y)
def models():
    return [dict(id=k,title=v[0],description=v[3],fields=[dict(name=n,unit=v[1][n],label=n.replace("_"," ")) for n in v[2]]) for k,v in MODELS.items()]
def plan(rows,weights,fields):
    """Entropy of noiseless predicted measurements, conditional on declared finite posterior."""
    if not rows or weights is None:return []
    result=[]
    for field in fields:
        mass=defaultdict(float)
        for r,w in zip(rows,weights):mass[r[field]]+=float(w)
        positive=[w for w in mass.values() if w>0]
        gain=-sum(w*log2(w) for w in positive) if positive else 0
        result.append(dict(field=field,expected_information_bits=round(max(0,gain),9),possible_outcomes=len(positive)))
    return sorted(result,key=lambda x:(-x["expected_information_bits"],x["field"]))
def geometry(model,selected,admitted):
    out=dict(kind="inverse",terrain=None,stars=[],points=[],lines=[],surface=None)
    def pt(id,xyz,chosen=False):
        out["points"].append(dict(id=id,label=id,xyz=list(map(float,xyz)),selected=chosen,style=dict(color="#ffd27d" if chosen else "#9dcfff",radius=.22,lit=False)))
    def line(coords,chosen=False):
        out["lines"].append(dict(vertices=[list(map(float,p)) for p in coords],selected=chosen))
    if model=="stellar":
        for r in admitted:pt("distance "+r["distance"],[float(r["distance"])*.07,0,0],r==selected)
    elif model=="math" or model=="molecule":
        for r in admitted:pt(str(r),[float(r["x"])*3,float(r["y"])*3,float(r.get("z",0))*3],r==selected)
        if model=="molecule":
            for i,p in enumerate(([0,0,0],[6,0,0],[0,6,0])):pt("known anchor "+str(i+1),p)
    elif selected is not None:
        r={k:float(v) for k,v in selected.items()}
        if model=="planet":
            a=r["axis"];c=r["offset"];b=(a*a-c*c)**.5
            line([[(a*cos(2*pi*i/128)-c)*3,b*sin(2*pi*i/128)*3,0] for i in range(129)],True);pt("focus",[0,0,0])
        elif model=="earth":
            n=17;vertices=[]
            for y in range(n):
                for x in range(n):vertices.append([x-8,y-8,(r["base"]+r["east"]*(x-8)/8+r["north"]*(y-8)/8)/2-5])
            tris=[]
            for y in range(n-1):
                for x in range(n-1):
                    j=y*n+x;tris.extend([j,j+n,j+1,j+1,j+n,j+n+1])
            out["surface"]=dict(vertices=vertices,triangles=tris)
            for x,y in ((8,8),(16,8),(8,16),(16,16)):pt("probe",vertices[y*n+x],True)
        elif model=="life":
            for i,a in enumerate(admitted):
                lo=float(a["younger_bound"]);hi=float(a["older_bound"]);age=float(a["age"])
                line([[(lo-105),i*.6,0],[(hi-105),i*.6,0]],a==selected);pt("age "+a["age"],[age-105,i*.6,0],a==selected)
        elif model=="artifact":
            w,h,d=r["width"]*2,r["height"]*2,r["depth"]*2
            corners=[(x,y,z) for x,y,z in product((-w,w),(-d,d),(-h,h))]
            for i,a in enumerate(corners):
                for b in corners[i+1:]:
                    if sum(x!=y for x,y in zip(a,b))==1:line([a,b],True)
    return out
def reconstruct(model,observations=(),candidate=0,limit=None):
    check(model in MODELS,"unknown inverse model")
    title,units,fields,description=MODELS[model]
    rows=[{k:fmt(v) for k,v in r.items()} for r in forward(model)]
    config={"rows":rows}
    variables={k:dict(unit=u,domain=dict(kind="finite",values=sorted({r[k] for r in rows},key=Decimal))) for k,u in units.items()}
    with tempfile.TemporaryDirectory(prefix="possibly-inverse-") as td:
        with Store(Path(td)/"state.sqlite") as s:
            fid=s.append(envelope("frame",dict(name="inverse-"+model,definition=description,axes=[dict(name=k,unit=u) for k,u in units.items()],handedness="not_applicable",epoch=None,time_scale=None)))
            sp=s.append(envelope("space",dict(name="inverse-"+model,frame_id=fid,variables=variables,generator=method("finite-rows-v1",config),predicates=[],prior=method("uniform-finite",{}),likelihood=method("independent-gaussian",{}),budget=dict(max_candidates=len(rows),timeout_ms=5000))))
            state=s.append(envelope("state",dict(space_id=sp,parent_id=None,evidence_ids=[],assignments={},created_utc=T0,note="Declared synthetic inverse model")))
            ids=[];log=[];evidence=[]
            check(len(observations)<=12,"observation cap")
            for i,o in enumerate(observations):
                n=o["variable"];check(n in fields,"not an observable model field")
                val=decimal(o["value"]);check(abs(val)<=1000000,"measurement range")
                kind=o.get("kind","exact");sigma=o.get("sigma");check(kind in ("exact","stddev"),"unsupported uncertainty")
                uncertainty={"kind":kind}
                if kind=="stddev":check(sigma is not None and decimal(sigma)>0 and decimal(sigma)>=Decimal("0.000001"),"invalid sigma");uncertainty["sigma"]=sigma
                else:check(sigma is None,"unexpected sigma")
                stamp=o.get("timestamp") or f"2026-12-09T00:00:{i+1:02d}Z";utc(stamp)
                rec=dict(variable=n,value=o["value"],kind=kind,sigma=sigma,timestamp=stamp)
                src=envelope("source",dict(origin="synthetic",locator="inverse:manual-hypothesis",revision="1",content_sha256=hash_bytes(canonical(rec)),retrieved_utc=stamp,rights=dict(license="owner-authored-research",terms="Synthetic demonstration",attribution="PossiblyEngine manual input",disposition="research_allowed")))
                eid=envelope("evidence",dict(space_id=sp,frame_id=fid,variable=n,unit=units[n],**{"class":"observation"},origin="synthetic",value=o["value"],uncertainty=uncertainty,sources=[identity(src)],parents=[],method=None,model=None,note="User-entered synthetic constraint; not an empirical measurement"))
                s.append_many([src,eid]);ids.append(identity(eid));log.append(rec)
                evidence.append(dict(id=identity(eid),record=eid["body"],sources=[src["body"]]))
                state=s.append(envelope("state",dict(space_id=sp,parent_id=state,evidence_ids=sorted(set(ids)),assignments={},created_utc=stamp,note="Added "+n)))
            result=solve(s,state,"posterior",config,limit=limit)
            candidates=result.get("candidates",[])
            check(not candidates or type(candidate) is int and 0<=candidate<len(candidates),"candidate outside admitted set")
            selected=candidates[candidate] if candidates else None
            candidate_ids=[identity({"model":model,"generator":result.get("config_sha256"),"row":row}) for row in candidates]
            # Do not label a Gaussian-conditioned finite sample a unique physical truth.
            weights=(result.get("posterior") or {}).get("weights")
            receipt=save_receipt(Path(td)/"receipts",result)
            return dict(schema="possibly.inverse.v1",domain="inverse-"+model,title=title,description=description,origin="synthetic",state_id=state,receipt_id=receipt,solver=result,fields=[dict(name=n,unit=units[n],label=n.replace("_"," ")) for n in fields],selected_index=candidate if selected else None,selected=selected,candidate_ids=candidate_ids,selected_id=candidate_ids[candidate] if selected else None,evidence=evidence,observation_log=log,geometry=geometry(model,selected,candidates),measurement_plan=plan(candidates,weights,fields),limitations="Finite declared model only. User observations are hypotheses. Gaussian weights conditional on uniform finite prior; missing alternatives outside the grid are not ruled out. Measurement planning assumes a perfect noiseless next reading.")


def compare(model,reference,current):
    """Replay two independent immutable constraint histories, never merge evidence."""
    def replay(ref):
        q=reconstruct(model,ref["observations"],ref["candidate"])
        check(q["solver"]["complete"] and q["selected"] is not None,"comparison requires a complete admitted candidate")
        check(q["state_id"]==ref["state_id"] and q["selected_id"]==ref["candidate_id"],"saved alternative no longer matches its replay")
        return q
    a,b=replay(reference),replay(current)
    units=MODELS[model][1]
    weights=lambda q: (q["solver"].get("posterior") or {}).get("weights")
    changes=[dict(field=k,unit=u,reference=a["selected"][k],current=b["selected"][k],delta=fmt(Decimal(b["selected"][k])-Decimal(a["selected"][k]))) for k,u in units.items() if a["selected"][k]!=b["selected"][k]]
    result=dict(schema="possibly.comparison.v1",model=model,same_evidence=a["state_id"]==b["state_id"],same_candidate=a["selected_id"]==b["selected_id"],reference_still_admitted=a["selected_id"] in b["candidate_ids"],current_admitted_in_reference=b["selected_id"] in a["candidate_ids"],changes=changes,
        reference=dict(state_id=a["state_id"],candidate_id=a["selected_id"],receipt_id=a["receipt_id"],count=a["solver"]["admitted_count"],selected=a["selected"],weight=weights(a)[a["selected_index"]] if weights(a) else None),
        current=dict(state_id=b["state_id"],candidate_id=b["selected_id"],receipt_id=b["receipt_id"],count=b["solver"]["admitted_count"],selected=b["selected"],weight=weights(b)[b["selected_index"]] if weights(b) else None),
        limitations="Synthetic bounded model only. Different observation histories are independent conditional spaces, not directly comparable posterior probabilities.")
    result["comparison_id"]=identity(result)
    return result
