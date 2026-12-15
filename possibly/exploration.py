"""Unified evidence navigation and bounded scientific interpretation.
No new observations are generated here. Every discovery cites a real source row
or an explicitly synthetic numerical experiment.
"""
import math
from .contract import canonical,hash_bytes,check
from .catalogue import load_layer
from .scientific_store import GAIA

DOMAINS=(
 ("space","Stars and deep sky","Navigate measured stars and angular observations."),
 ("planet","Planetary systems","Inspect published host and orbital measurements."),
 ("earth","Earth","Explore sampled elevation and separately sourced imagery."),
 ("life","Life and deep time","Read fossil age bounds and museum occurrences."),
 ("molecule","Molecular world","Explore deposited atoms and computed conformers separately."),
 ("artifact","Artifacts and images","Inspect measured image and mesh evidence."),
 ("math","Possibility laboratory","Explore numerical and synthetic experiments."))
def domain(key):
    if key=="exoplanets":return "planet"
    if GAIA.fullmatch(key) or key.startswith("roman-") or key=="hyg":return "space"
    if key in ("srtm","copernicus","osm"):return "earth"
    if key.startswith("pbdb-") or key=="gbif":return "life"
    if key.startswith(("pdb-","pubchem-")):return "molecule"
    if key=="coco" or key.startswith("mesh-"):return "artifact"
    if key=="worlds":return "math"
    return None
def stations(entries):
    result=[]
    for key,title,description in DOMAINS:
        layers=[e for e in entries if domain(e["key"])==key]
        result.append(dict(id=key,title=title,description=description,layers=layers,rows=sum(e["rows"] for e in layers),available=bool(layers)))
    return result
def number(v):
    if v is None:return None
    f=float(v);check(math.isfinite(f),"invalid measurement");return f
def interpretation(layer,i):
    check(type(i) is int and 0<=i<len(layer["rows"]),"invalid selection")
    row=layer["rows"][i];v=row["values"];key=layer["key"];d=domain(key)
    facts=[dict(field=k,value=x,unit=layer["columns"][k]) for k,x in v.items()]
    evidence=dict(key=key,candidate=i,record_id=row["id"],layer_sha256=hash_bytes(canonical(layer)),source_sha256=layer["source"]["content_sha256"])
    detail={}
    if d=="planet":
        a=number(v.get("orbit_au"));period=number(v.get("period"))
        detail=dict(host=row["note"].split("; coordinates refer to host",1)[0].removeprefix("Host "),semi_major_axis_au=a,period_days=period,planet_position=None,eccentricity=None,inclination=None,phase=None,interpretation="Host position is observed composite data, not planet position. A circular orbit is an illustrative scenario only.")
        if a is not None and a>0:
            detail["orbit_scenario"]=dict(radius_au=a,period_days=period,origin="hypothetical circular orbit at reported semi-major axis",points=[[a*math.cos(2*math.pi*j/128),a*math.sin(2*math.pi*j/128),0] for j in range(129)])
    elif d=="earth":
        detail=dict(frame=layer["frame"],elevation_m=number(v.get("height")),longitude_deg=number(v.get("lon")),latitude_deg=number(v.get("lat")),interpretation="Separate source datum, no invented elevation or geographic detail.")
    elif d=="life":
        detail=dict(age_min_ma=number(v.get("min_age")),age_max_ma=number(v.get("max_age")),occurrence_year=number(v.get("year")),coordinate_uncertainty_m=number(v.get("uncertainty")),interpretation="Fossil age bounds are not lifetimes; occurrence is not abundance or absence.")
    elif d=="molecule":
        detail=dict(atom_xyz_angstrom=[number(v.get(k)) for k in "xyz"],model_kind="computed conformer" if key.startswith("pubchem-") else "deposited structure",physical_radius=None,bonds=None,interpretation="Atom coordinates only; no invented bonds or folding dynamics.")
    elif d=="artifact":
        detail=dict(interpretation="Recorded image or mesh metrics, not an object reconstruction; no authorship/material inference.")
    elif d=="math":
        detail=dict(interpretation="Synthetic generator outputs, not measured worlds.")
    else:detail=dict(interpretation="Catalogue measurements retain source frame and uncertainties; angular detections do not establish depth.")
    return dict(schema="possibly.exploration.v1",domain=d,evidence=evidence,record_label=row["label"],origin=layer["origin"],frame=layer["frame"],facts=facts,detail=detail,source=layer["source"],limitations=layer["limitations"])
def discovery(layer,i):
    data=interpretation(layer,i)
    # Only answerable questions, drawn from exact source values; missing is not zero.
    facts=[f for f in data["facts"] if f["value"] is not None]
    if not facts:return None
    fact=facts[i%len(facts)]
    token=hash_bytes(canonical({"evidence":data["evidence"],"field":fact["field"],"value":fact["value"]}))
    return dict(id=token,evidence=data["evidence"],question="Find the reported "+fact["field"]+" ("+fact["unit"]+") in "+data["record_label"]+".",field=fact["field"],unit=fact["unit"],answer=fact["value"],origin=data["origin"])
def verify_discovery(layer,i,token,answer):
    q=discovery(layer,i);check(q is not None and q["id"]==token,"stale discovery")
    from decimal import Decimal,InvalidOperation
    try:ok=Decimal(answer).is_finite() and Decimal(answer)==Decimal(q["answer"])
    except (InvalidOperation,ValueError,TypeError):ok=False
    return dict(id=token,correct=ok,evidence=q["evidence"],origin=q["origin"],message="Recorded measurement identified." if ok else "Compare your answer with the exact reported value and units.")
