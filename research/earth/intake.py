"""Bounded live geographic acquisition. Keep source products separate."""
import argparse,datetime,hashlib,json,math,resource,time,urllib.request,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
HERE=Path(__file__).parent
CONF=json.loads((HERE/"sources.json").read_text())
def require(c,m):
    if not c:raise ValueError(m)
def dump(path,d):Path(path).write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")
def download(url,path,limit):
    t=time.perf_counter();h=hashlib.sha256();size=0
    req=urllib.request.Request(url,headers={"User-Agent":"PossiblyEngine/1.0 bounded research (https://github.com/SouthPaw302/PossiblyEngine)"})
    with urllib.request.urlopen(req,timeout=75) as r,open(path,"wb") as f:
        headers={k:r.headers.get(k) for k in ("Content-Type","ETag","Last-Modified","Content-Length")}
        final=r.geturl()
        while True:
            b=r.read(1<<20)
            if not b:break
            size+=len(b);require(size<=limit,"download cap exceeded")
            f.write(b);h.update(b)
    require(size>0,"empty source")
    return {"requested_url":url,"final_url":final,"bytes":size,"sha256":h.hexdigest(),"headers":headers,"retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"download_ms":(time.perf_counter()-t)*1000}
def grid():
    w,s,e,n=CONF["bbox"];g=CONF["grid"]
    return [(float(x),float(y)) for y in np.linspace(s,n,g) for x in np.linspace(w,e,g)]
def raster(path,source,out):
    import rasterio
    from rasterio.windows import Window
    from pyproj import Geod
    t=time.perf_counter();xy=grid()
    with rasterio.open(path) as d:
        require(d.crs is not None and d.crs.to_epsg()==4326,"unexpected horizontal CRS")
        require(d.count==1 and d.width>=1000 and d.height>=1000,"unexpected raster dimensions")
        require(d.transform.a>0 and d.transform.e<0 and abs(d.transform.b)+abs(d.transform.d)<1e-12,"unexpected orientation")
        require(abs(d.transform.a-1/3600)<1e-6 and abs(d.transform.e+1/3600)<1e-6,"unexpected spacing")
        rc=[d.index(x,y) for x,y in xy];rr,cc=map(np.asarray,zip(*rc))
        require(rr.min()>=0 and cc.min()>=0 and rr.max()<d.height and cc.max()<d.width,"sample outside tile")
        win=Window(int(cc.min()),int(rr.min()),int(cc.max()-cc.min()+1),int(rr.max()-rr.min()+1))
        a=d.read(1,window=win,masked=True)
        vals=a[rr-rr.min(),cc-cc.min()]
        valid=~np.ma.getmaskarray(vals)&np.isfinite(vals.data)&(vals.data>-1000)&(vals.data<10000)
        require(valid.sum()>=len(xy)*.95,"insufficient valid pixels")
        records=[{"lon":x,"lat":y,"height_m":float(v) if ok else None,"row":int(r),"col":int(c)} for (x,y),v,ok,r,c in zip(xy,vals.data,valid,rr,cc)]
        # Check sample alignment against pixel centers and alternate API.
        checks=list(range(0,len(xy),101))
        for i in checks:
            px,py=d.xy(int(rr[i]),int(cc[i]));x,y=xy[i]
            require(abs(px-x)<=abs(d.transform.a)/2+1e-9 and abs(py-y)<=abs(d.transform.e)/2+1e-9,"pixel alignment failed")
            v=next(d.sample([xy[i]],masked=True))[0]
            if valid[i]:require(abs(float(v)-float(vals.data[i]))<1e-6,"sample replay mismatch")
        g=Geod(ellps="WGS84");cx,cy=xy[len(xy)//2]
        _,_,dx=g.inv(cx,cy,cx+d.transform.a,cy);_,_,dy=g.inv(cx,cy,cx,cy+d.transform.e)
        m={"shape":[d.height,d.width],"dtype":d.dtypes[0],"crs":d.crs.to_string(),"transform":list(d.transform),"bounds":list(d.bounds),"nodata":d.nodata if d.nodata is None or math.isfinite(d.nodata) else str(d.nodata),"tags":d.tags(),"pixel_spacing_m_at_roi":[abs(dx),abs(dy)],"valid_samples":int(valid.sum()),"samples":len(xy),"min_m":float(vals.data[valid].min()),"max_m":float(vals.data[valid].max()),"mean_m":float(vals.data[valid].mean()),"independent_sample_checks":len(checks),"read_ms":(time.perf_counter()-t)*1000}
    dump(out/"samples.json",records)
    return m
def osm(path,out):
    from pyproj import Geod
    t=time.perf_counter()
    root=ET.parse(path).getroot();require(root.tag=="osm","unexpected response")
    # Do not store contributor identities or raw XML in the artifact.
    nodes={n.attrib["id"]:(float(n.attrib["lon"]),float(n.attrib["lat"])) for n in root.findall("node")}
    ways=root.findall("way");relations=root.findall("relation")
    roads=[];types={};missing=0;lengths=[];geod=Geod(ellps="WGS84")
    for way in ways:
        tags={t.attrib["k"]:t.attrib["v"] for t in way.findall("tag")}
        if "highway" not in tags:continue
        refs=[n.attrib["ref"] for n in way.findall("nd")]
        types[tags["highway"]]=types.get(tags["highway"],0)+1
        roads.append(way)
        if any(r not in nodes for r in refs):missing+=1;continue
        points=[nodes[r] for r in refs]
        lengths.append(sum(geod.inv(a[0],a[1],b[0],b[1])[2] for a,b in zip(points,points[1:])))
    w,s,e,n=CONF["bbox"]
    inside=sum(w<=x<=e and s<=y<=n for x,y in nodes.values())
    require(inside>0 and roads and lengths,"empty geographic extract")
    require(all(math.isfinite(v) and v>=0 for v in lengths),"invalid geodesic")
    return {"nodes":len(nodes),"nodes_inside_bbox":inside,"ways":len(ways),"relations":len(relations),"highway_ways":len(roads),"highway_types":types,"complete_highway_ways":len(lengths),"incomplete_highway_ways":missing,"sum_complete_way_lengths_m":sum(lengths),"length_scope":"whole returned ways, can extend beyond bbox and overlap; not network length or navigability","read_ms":(time.perf_counter()-t)*1000}
def main():
    p=argparse.ArgumentParser();p.add_argument("--source",choices=list(CONF["sources"]),required=True);p.add_argument("--output",required=True);p.add_argument("--cache",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True);cache=Path(a.cache);cache.mkdir(parents=True,exist_ok=True)
    src=CONF["sources"][a.source];raw=cache/(a.source+(".osm" if a.source=="osm" else ".tif"))
    receipt=download(src["url"],raw,10_000_000 if a.source=="osm" else 150_000_000)
    dump(out/"download.json",receipt)
    metrics=osm(raw,out) if a.source=="osm" else raster(raw,src,out)
    result={"status":"PASS_EXECUTION","source":a.source,"bbox":CONF["bbox"],"provenance":src,"download":receipt,"metrics":metrics,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"evidence_class":"provider_derived_observation"}
    dump(out/"result.json",result);print("EARTH_RESULT "+json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":main()
