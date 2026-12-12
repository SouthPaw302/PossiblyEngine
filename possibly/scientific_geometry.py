"""Display geometry for angular footprints and numeric evidence; no invented locations."""
import math
import numpy as np

def direction(ra,dec):
    ra,dec=float(ra),float(dec)
    if not 0<=ra<=360 or not -90<=dec<=90:raise ValueError("invalid sky coordinates")
    a,d=map(math.radians,(ra,dec))
    return np.array([math.cos(d)*math.cos(a),math.cos(d)*math.sin(a),math.sin(d)])

def point(r,i,candidate,xyz,color="#9dcfff"):
    return dict(id=r["id"],label=r["label"],xyz=xyz,selected=i==candidate,
                style=dict(radius=.16,color=color,lit=False))

def angular_geometry(layer,indices,candidate):
    rows=layer["rows"]
    dirs={i:direction(r["values"]["ra"],r["values"]["dec"]) for i,r in enumerate(rows)
          if r["values"].get("ra") is not None and r["values"].get("dec") is not None}
    if not dirs:return [],[],[]
    center=np.sum(list(dirs.values()),axis=0)
    if np.linalg.norm(center)<1e-10:raise ValueError("ambiguous sky projection")
    center/=np.linalg.norm(center)
    east=np.cross([0.,0.,1.],center)
    east=east/np.linalg.norm(east) if np.linalg.norm(east)>1e-10 else np.array([0.,1.,0.])
    north=np.cross(center,east)
    def proj(v):
        if v@center<=0:raise ValueError("field exceeds hemisphere")
        return [float(v@east),float(v@north)]
    xy={i:proj(v) for i,v in dirs.items()}
    polygons={}
    for i,r in enumerate(rows):
        if "s_region=" not in r["note"]:continue
        parts=r["note"].split("s_region=",1)[1].split()
        if parts[:2]!=["POLYGON","ICRS"] or len(parts)<8 or len(parts)>130 or len(parts[2:])%2:raise ValueError("invalid footprint")
        coords=list(map(float,parts[2:]))
        polygons[i]=[proj(direction(a,d)) for a,d in zip(coords[::2],coords[1::2])]
    allxy=np.array(list(xy.values())+[v for p in polygons.values() for v in p])
    lo=allxy.min(axis=0);hi=allxy.max(axis=0);mid=(lo+hi)/2
    scale=28/max(float((hi-lo).max()),1e-12)
    def display(v):return [float((v[0]-mid[0])*scale),float((v[1]-mid[1])*scale),0.]
    pts=[point(rows[i],i,candidate,display(xy[i]),"#83e1e1") for i in indices if i in xy]
    for p in pts:
        r=rows[next(i for i in indices if rows[i]["id"]==p["id"])]
        m=r["values"].get("magnitude")
        if m is not None:p["style"]["radius"]=max(.06,min(.28,.26-.008*float(m)))
    lines=[dict(id=rows[i]["id"],vertices=[display(v) for v in polygons[i]+[polygons[i][0]]],selected=i==candidate)
           for i in indices if i in polygons]
    return pts,lines,["ICRS east angular projection","ICRS north angular projection"]

def numeric_geometry(layer,indices,candidate):
    rows=layer["rows"];cols=layer["columns"]
    keys=["min_age","max_age"] if "min_age" in cols and "max_age" in cols else [
        k for k in cols if any(r["values"].get(k) is not None for r in rows)][:3]
    ranges={}
    for k in keys:
        vals=[float(r["values"][k]) for r in rows if r["values"].get(k) is not None]
        if vals:ranges[k]=(min(vals),max(vals))
    keys=[k for k in keys if k in ranges]
    if not keys:return [],[],[]
    def norm(k,v):
        a,b=ranges[k]
        return 28*(float(v)-a)/(b-a)-14 if b>a else 0.
    pts=[];lines=[]
    if keys==["min_age","max_age"]:
        a=min(ranges["min_age"][0],ranges["max_age"][0]);b=max(ranges["min_age"][1],ranges["max_age"][1])
        def age(v):return 28*(float(v)-a)/max(b-a,1e-12)-14
        for i in indices:
            r=rows[i];v=r["values"]
            if v["min_age"] is None or v["max_age"] is None:continue
            y=28*i/max(1,len(rows)-1)-14 if len(rows)>1 else 0.
            x1,x2=age(v["min_age"]),age(v["max_age"])
            pts.append(point(r,i,candidate,[(x1+x2)/2,y,0.],"#d6b47d"))
            lines.append(dict(id=r["id"],vertices=[[x1,y,0.],[x2,y,0.]],selected=i==candidate))
        return pts,lines,["geological age Ma (common scale)","record index (layout only)"]
    for i in indices:
        r=rows[i];v=r["values"]
        if not all(v.get(k) is not None for k in keys):continue
        xyz=[norm(k,v[k]) for k in keys]+[0.]*(3-len(keys))
        pts.append(point(r,i,candidate,xyz))
    return pts,lines,[f"{k} ({cols[k]}; independently normalized)" for k in keys]
