"""Database-backed Gaia NESTED HEALPix browsing, keyset pagination and provenance.

Uses only active tiled catalogue samples, not a complete astronomical census.
Gaia source_id is a decimal string externally; SQLite's signed 64-bit integer
range accommodates every legal ID (12 * 2**59 < 2**63).
"""
from __future__ import annotations
import base64,json,re
from .contract import canonical,hash_bytes,parse,check
from .catalogue import validate_layer
from .presentation import marker_style
from .stellar_stream import SCALE
MAX_LEVEL=12
MAX_PAGE=768
ID=re.compile(r"(?:0|[1-9][0-9]{0,18})\Z")
JOIN="""FROM records r JOIN active a ON a.digest=r.digest
WHERE r.namespace=? AND a.layer_key GLOB ? AND CAST(r.record_id AS INTEGER)>=?
AND CAST(r.record_id AS INTEGER)<?"""
def bounds(level,pixel):
    check(type(level) is int and 0<=level<=MAX_LEVEL and type(pixel) is int and 0<=pixel<12*4**level,"invalid NESTED pixel")
    width=1<<(59-2*level)
    return pixel*width,(pixel+1)*width
def node_for(sid,level):
    check(type(sid) is str and ID.fullmatch(sid) and 0<=int(sid)<12*(1<<59),"invalid source ID")
    check(type(level) is int and 0<=level<=MAX_LEVEL,"invalid level")
    return int(sid)>>(59-2*level)
def encode_cursor(scope,last):
    return base64.urlsafe_b64encode(canonical({**scope,"after":last})).decode("ascii").rstrip("=")
def decode_cursor(token,scope,lo,hi):
    check(type(token) is str and len(token)<=1024 and re.fullmatch(r"[A-Za-z0-9_-]+",token),"invalid page cursor")
    try:
        value=parse(base64.b64decode(token+"="*(-len(token)%4),altchars=b"-_",validate=True))
        check(type(value) is dict and set(value)==set(scope)|{"after"} and all(value[k]==v for k,v in scope.items()),"cursor scope or snapshot changed")
        after=value["after"]
        check(type(after) is str and ID.fullmatch(after) and lo<=int(after)<hi,"cursor outside region")
        return int(after)
    except (ValueError,TypeError,KeyError) as exc:
        raise ValueError("invalid or stale page cursor") from exc
def page(store,release,level,pixel,limit=256,cursor=None,*,expected_manifest=None):
    check(release in ("DR3","DR4") and type(limit) is int and 1<=limit<=MAX_PAGE,"invalid page scope")
    lo,hi=bounds(level,pixel);ns="gaia-"+release.lower()
    args=(ns,ns+"-tile-*",lo,hi)
    db=store.db
    db.execute("BEGIN")
    try:
        m=store.current_manifest();signature=hash_bytes(canonical(m))
        check(expected_manifest is None or signature==expected_manifest,"database changed; restart verified snapshot")
        tiles={e["key"]:e for e in m["layers"] if re.fullmatch(ns+r"-tile-(?:0[0-9]|1[01])(?:-shell-01)?",e["key"])}
        root=pixel//(4**level);key=f"{ns}-tile-{root:02}"
        scope={"manifest":signature,"release":release,"level":level,"pixel":pixel}
        after=lo-1 if cursor is None else decode_cursor(cursor,scope,lo,hi)
        matching=db.execute("SELECT COUNT(*) "+JOIN,args).fetchone()[0]
        children=[]
        if level<MAX_LEVEL:
            width=(hi-lo)//4
            counts=dict(db.execute("SELECT CAST(r.record_id AS INTEGER)/?,COUNT(*) "+JOIN+" GROUP BY 1",(width,*args)))
            children=[{"pixel":pixel*4+i,"level":level+1,"sample_rows":counts.get(pixel*4+i,0)} for i in range(4)]
            check(sum(c["sample_rows"] for c in children)==matching,"child count mismatch")
        found=db.execute("SELECT r.record_id,r.ordinal,r.digest,a.layer_key "+JOIN+
                         " AND CAST(r.record_id AS INTEGER)>? ORDER BY CAST(r.record_id AS INTEGER) LIMIT ?",(*args,after,limit+1)).fetchall()
        layers={};points=[];last=after
        for sid,ordinal,digest,layer_key in found[:limit]:
            check(layer_key in (key,key+"-shell-01") and node_for(sid,level)==pixel and int(sid)>last,"invalid or duplicate indexed source ID")
            if digest not in layers:
                raw=db.execute("SELECT data FROM revisions WHERE digest=?",(digest,)).fetchone()[0]
                check(hash_bytes(raw)==digest==tiles[layer_key]["sha256"],"indexed revision mismatch")
                layers[digest]=validate_layer(parse(raw))
            d=layers[digest];r=d["rows"][ordinal];check(r["id"]==sid,"record index mismatch")
            points.append({"id":sid,"label":r["label"],"key":layer_key,"candidate":ordinal,
                           "xyz":[float(r["values"][k])*SCALE for k in ("x","y","z")],
                           "style":marker_style("stellar",r,d["columns"]),"layer_sha256":digest,
                           "source_sha256":d["source"]["content_sha256"]})
            last=int(sid)
        return {"schema":"possibly.stellar-page.v1","release":release,"level":level,"pixel":pixel,
                "base_pixel":root,"base_sample_available":key in tiles,"base_regions_sampled":len([k for k in tiles if not k.endswith("-shell-01")]),
                "manifest_sha256":signature,"sample_rows":matching,"children":children,
                "points":points,"next_cursor":encode_cursor(scope,str(last)) if len(found)>limit else None,
                "limitations":"Bounded high-SNR sampled catalogue records only. Empty child means no stored sample, not an empty sky."}
    finally:db.rollback()
