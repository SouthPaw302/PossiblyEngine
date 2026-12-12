"""Local, provenance-bound cross-catalogue candidate associations.

Angular proximity is NOT an identity match. No cross-release ID equivalence,
epoch transformation, covariance inference, distance copying or source fusion.
"""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import math,re
import numpy as np
from scipy.spatial import cKDTree
from .catalogue import load_layer
from .contract import canonical,hash_bytes,parse,check
from .scientific_store import namespace,GAIA,value_digest

FAMILIES=("gaia-dr3","gaia-dr4","hyg","exoplanets","roman-wfi-sources")
ARCSEC=180*3600/math.pi
RADIUS=30.0
MAX_PER_FAMILY=8
LIMITATIONS="Angular candidates only, not established identities. Frames are approximately equatorial; source epochs and proper-motion/covariance information are not harmonized. A nonmatch is not absence. Roman distances remain unknown. Exoplanet positions refer to hosts, not planets."
def family(key):
    n=namespace(key)
    return n if n in FAMILIES else None
def finite(v):
    if v is None:return None
    x=float(v);return x if math.isfinite(x) else None
def direction(layer,row):
    """Only approved source-specific angular frames; never arbitrary geometry."""
    k=family(layer["key"]);v=row["values"];c=layer["columns"]
    if k in ("gaia-dr3","gaia-dr4","roman-wfi-sources"):
        check(c.get("ra")==c.get("dec")=="deg" and layer["frame"].startswith("ICRS"),"unverified angular frame")
        a,d=finite(v["ra"]),finite(v["dec"])
        if a is None or d is None:return None
        check(0<=a<360 and -90<=d<=90,"angular coordinate range")
        a,d=map(math.radians,(a,d));return np.array([math.cos(d)*math.cos(a),math.cos(d)*math.sin(a),math.sin(d)])
    if k in ("hyg","exoplanets"):
        check(layer["frame"]==("J2000 equatorial heliocentric Cartesian" if k=="hyg" else "archive equatorial coordinates"),"unverified Cartesian frame")
        check(all(c.get(axis)=="pc" for axis in "xyz"),"Cartesian unit mismatch")
        xyz=[finite(v.get(axis)) for axis in "xyz"]
        if any(x is None for x in xyz):return None
        a=np.array(xyz);norm=np.linalg.norm(a)
        if norm<=0:return None
        return a/norm
    return None
@dataclass(frozen=True)
class Entry:
    family:str
    key:str
    ordinal:int
    id:str
    label:str
    layer_sha256:str
    source_sha256:str
    distance_pc:float|None
    distance_sigma_pc:float|None
    epoch:float|None
    host:str|None
    value_hash:str
    def ref(self):
        return dict(family=self.family,key=self.key,candidate=self.ordinal,record_id=self.id,label=self.label,
                    layer_sha256=self.layer_sha256,source_sha256=self.source_sha256,distance_pc=self.distance_pc,
                    distance_sigma_pc=self.distance_sigma_pc,epoch=self.epoch,host=self.host)
def entry(d,i,digest):
    r=d["rows"][i];v=r["values"];k=family(d["key"])
    host=r["note"].split("; coordinates refer to host",1)[0].removeprefix("Host ") if k=="exoplanets" else None
    return Entry(k,d["key"],i,r["id"],r["label"],digest,d["source"]["content_sha256"],None if k=="roman-wfi-sources" else finite(v.get("distance")),finite(v.get("distance_sigma")),finite(v.get("epoch")),host,value_digest(d,r))
class CatalogueIndex:
    def __init__(self,directory,signature):
        self.directory=Path(directory);self.signature=signature
        m=parse((self.directory/"manifest.json").read_bytes())
        self.groups={k:[] for k in FAMILIES};self.vectors={k:[] for k in FAMILIES};self.selected={};seen={}
        for e in sorted(m["layers"],key=lambda x:x["key"]):
            k=family(e["key"])
            if k is None:continue
            d=load_layer(self.directory,e["key"])
            for i,r in enumerate(d["rows"]):
                vec=direction(d,r)
                if vec is None:continue
                obj=entry(d,i,e["sha256"]);identity=(k,obj.id)
                self.selected[(obj.key,i)]=(obj,vec)
                if identity in seen:
                    check(seen[identity].value_hash==obj.value_hash,"conflicting active identity; resolve before cross-catalogue comparison")
                    continue
                seen[identity]=obj
                self.groups[k].append(obj);self.vectors[k].append(vec)
        self.trees={k:cKDTree(np.asarray(v)) for k,v in self.vectors.items() if v}
    def lookup(self,key,candidate,radius=RADIUS):
        check(type(candidate) is int and 0<=candidate<=4095 and math.isfinite(radius) and 0<radius<=120,"invalid association scope")
        if (key,candidate) not in self.selected:
            return dict(schema="possibly.cross-catalogue.v1",manifest_sha256=self.signature,status="NO_COMPARABLE_DIRECTION",source=None,groups=[],limitations=LIMITATIONS)
        obj,vec=self.selected[(key,candidate)];groups=[]
        chord=2*math.sin(radius/ARCSEC/2)
        for k in FAMILIES:
            if k==obj.family:continue
            inds=self.trees[k].query_ball_point(vec,chord+1e-15) if k in self.trees else []
            candidates=[]
            for i in inds:
                other=self.groups[k][i];v=self.vectors[k][i]
                angle=math.atan2(float(np.linalg.norm(np.cross(vec,v))),float(np.dot(vec,v)))*ARCSEC
                if angle>radius+1e-9:continue
                delta=abs(obj.distance_pc-other.distance_pc) if obj.distance_pc is not None and other.distance_pc is not None else None
                candidates.append(dict(target=other.ref(),separation_arcsec=angle,distance_difference_pc=delta,
                    relation="angular_candidate_unconfirmed",identity_confirmed=False,
                    same_numeric_gaia_id_hint=obj.family.startswith("gaia-") and k.startswith("gaia-") and obj.id==other.id))
            candidates.sort(key=lambda c:(c["separation_arcsec"],c["target"]["record_id"]))
            groups.append(dict(family=k,matching=len(candidates),truncated=len(candidates)>MAX_PER_FAMILY,candidates=candidates[:MAX_PER_FAMILY]))
        return dict(schema="possibly.cross-catalogue.v1",manifest_sha256=self.signature,status="CANDIDATES" if any(g["matching"] for g in groups) else "NO_CANDIDATES_IN_SAMPLE",source=obj.ref(),radius_arcsec=radius,groups=groups,limitations=LIMITATIONS)
@lru_cache(maxsize=2)
def cached(directory,signature,stamps):
    return CatalogueIndex(directory,signature)
def index(directory):
    directory=Path(directory).resolve();raw=(directory/"manifest.json").read_bytes();m=parse(raw)
    stamps=tuple((e["key"],(directory/(e["key"]+".json")).stat().st_mtime_ns,(directory/(e["key"]+".json")).stat().st_size) for e in m["layers"] if family(e["key"]))
    return cached(str(directory),hash_bytes(raw),stamps)
def associations(directory,key,candidate,radius=RADIUS):
    return index(directory).lookup(key,candidate,radius)
