"""Bounded Gaia and Roman commissioning intake; no invented geometry or bulk mirror."""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import re
import urllib.request
import urllib.parse
from pathlib import Path
from possibly.catalogue import write_layer, load_layer, selection, number, SCHEMA
from possibly.contract import canonical
from possibly import Store

GAIA = ("https://gea.esac.esa.int/tap-server/tap/sync",
        "https://gaia.aip.de/tap/sync",
        "https://gaia.ari.uni-heidelberg.de/tap/sync")
MAST = "https://archive.stsci.edu/missions-and-data/roman"
LIMIT = 4096

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def row(id, label, values, note):
    return dict(id=str(id), label=str(label)[:256],
                values={k:number(v) for k,v in values.items()}, note=note)

def layer(key, title, frame, cols, source, note, rows):
    return dict(schema=SCHEMA, key=key, title=title, frame=frame,
                columns=cols, origin="empirical", evidence_class="derived",
                source=source, limitations=note, rows=rows)

def source(locator, revision, raw, receipt, license, terms, credit, stamp):
    return dict(locator=locator, revision=revision, content_sha256=digest(raw),
                artifact_sha256=digest(receipt), retrieved_utc=stamp,
                license=license, terms=terms, attribution=credit)

def gaia_query(release, limit):
    require(release in ("DR3","DR4") and 1 <= limit <= LIMIT, "invalid scope")
    # High-SNR nearby sample; no completeness claim, no arbitrary source ID transfer.
    return (f"SELECT TOP {limit} source_id,ref_epoch,ra,dec,parallax,parallax_error,"
            f"pmra,pmdec,phot_g_mean_mag FROM gaia{release.lower()}.gaia_source "
            "WHERE parallax > 20 AND parallax_error > 0 "
            "AND parallax > 10 * parallax_error")

GAIA_COLS = dict(x="pc",y="pc",z="pc",ra="deg",dec="deg",parallax="mas",
                 parallax_error="mas",distance="pc",distance_sigma="pc",epoch="yr",
                 pmra="mas/yr",pmdec="mas/yr",magnitude="mag")

def gaia_rows(raw, limit, release, min_parallax=20):
    r=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    required={"source_id","ref_epoch","ra","dec","parallax","parallax_error",
              "pmra","pmdec","phot_g_mean_mag"}
    require(required <= set(r.fieldnames or []), "unexpected Gaia schema")
    rows=[]; seen=set()
    for x in r:
        sid=x["source_id"]
        require(sid.isascii() and sid.isdigit() and sid not in seen, "invalid or duplicate Gaia ID")
        a,d,p,e,epoch=[float(x[k]) for k in ("ra","dec","parallax","parallax_error","ref_epoch")]
        require(all(map(math.isfinite,(a,d,p,e,epoch))) and 0<=a<360 and -90<=d<=90
                and p>min_parallax and e>0 and p>10*e and 1900<=epoch<=2100, "invalid Gaia astrometry")
        dist=1000/p; ar,dr=map(math.radians,(a,d))
        xyz=[dist*math.cos(dr)*math.cos(ar),dist*math.cos(dr)*math.sin(ar),dist*math.sin(dr)]
        vals=dict(zip(("x","y","z"),xyz))
        vals.update(ra=x["ra"],dec=x["dec"],parallax=x["parallax"],
                    parallax_error=x["parallax_error"],distance=dist,
                    distance_sigma=1000*e/(p*p),epoch=x["ref_epoch"],
                    pmra=x["pmra"] or None,pmdec=x["pmdec"] or None,
                    magnitude=x["phot_g_mean_mag"] or None)
        rows.append(row(sid,f"Gaia {release} {sid}",vals,
                        "Catalogue astrometry; inverse parallax and linearized distance uncertainty; no covariance or zero-point correction."))
        seen.add(sid)
        require(len(rows)<=limit,"Gaia result exceeds bound")
    require(rows,"empty Gaia result")
    return rows

def get_gaia(release,limit,rawdir,query=None,min_parallax=20,async_first=False):
    query=query or gaia_query(release,limit)
    errors=[]
    from tools.gaia_tap import async_csv
    routes=[(GAIA[0],"async"),(GAIA[0],"sync")] if async_first else [(e,"sync") for e in GAIA]
    for endpoint,transport in routes:
        try:
            body=urllib.parse.urlencode(dict(REQUEST="doQuery",LANG="ADQL",FORMAT="csv",QUERY=query)).encode()
            req=urllib.request.Request(endpoint,data=body,headers={"User-Agent":"PossiblyEngine bounded astronomy research"})
            if transport=="async":raw=async_csv(endpoint,query)
            else:
                with urllib.request.urlopen(req,timeout=100) as response:raw=response.read(4_000_001)
            require(len(raw)<=4_000_000,"response too large")
            rows=gaia_rows(raw,limit,release,min_parallax)
        except (OSError,ValueError,KeyError,UnicodeError,TypeError) as e:
            errors.append(dict(endpoint=endpoint,transport=transport,error=str(e)[:500]))
            continue
        stamp=now()
        receipt=canonical(dict(endpoint=endpoint,transport=transport,query=query,release=release,raw_sha256=digest(raw),
                               retrieved_utc=stamp,prior_failures=errors,rows=len(rows)))
        (rawdir/"catalogue.csv").write_bytes(raw);(rawdir/"intake.json").write_bytes(receipt)
        src=source(endpoint,release+":"+digest(query.encode()),raw,receipt,"CC-BY-NC-3.0-IGO",
                   "Noncommercial research only; ESA authorization for commercial use; https://www.cosmos.esa.int/web/gaia/credit-and-acknowledgement",
                   "ESA Gaia / DPAC",stamp)
        return layer("gaia-"+release.lower(),f"Gaia {release} expanded nearby high-SNR sample",
                     "ICRS barycentric astrometry; reference epoch per row; derived Cartesian parsecs",
                     GAIA_COLS,src,"Bounded selected sample within approximate 50 pc; not a complete census. Distances are estimates.",rows)
    (rawdir/"failures.json").write_bytes(canonical(errors))
    raise RuntimeError("All authorized Gaia TAP endpoints failed: "+json.dumps(errors))

def table_bytes(t):
    b=io.StringIO()
    t.write(b,format="ascii.ecsv")
    return b.getvalue().encode()

def footprint_center(region):
    # STC-S polygon; spherical vertex mean, not a measured object position.
    parts=str(region).split()
    require(len(parts)>=8 and parts[:2]==["POLYGON","ICRS"] and len(parts[2:])%2==0,"invalid ICRS polygon")
    angles=list(map(float,parts[2:])); vectors=[]
    for a,d in zip(angles[::2],angles[1::2]):
        require(math.isfinite(a) and math.isfinite(d) and 0<=a<=360 and -90<=d<=90,"invalid footprint")
        a,d=map(math.radians,(a,d))
        vectors.append((math.cos(d)*math.cos(a),math.cos(d)*math.sin(a),math.sin(d)))
    x,y,z=[sum(p[j] for p in vectors) for j in range(3)]
    require(math.sqrt(x*x+y*y+z*z)>1e-9,"ambiguous footprint")
    return math.degrees(math.atan2(y,x))%360,math.degrees(math.atan2(z,math.hypot(x,y)))

def get_roman(limit,rawdir):
    from astroquery.mast import MastMissions
    from astropy.table import Table
    # Official archive manual recommends roman_wfi; notebook uses roman.
    columns=["program","visit_id","optical_element","exposure_type","detector",
             "productLevel","exposure_time","exposure_start_time"]
    criteria=dict(fileSetName="r0100601001*003_*_wfi02_f106",select_cols=columns,limit=min(limit,128))
    errors=[]
    for mission in ("roman_wfi","roman"):
        try:
            m=MastMissions(mission=mission)
            t=m.query_criteria(**criteria)
            require(0<len(t)<=min(limit,128),"empty or oversized Roman result")
            require(set(columns+["fileSetName","s_region"])<=set(t.colnames),"unexpected Roman schema")
            rows=[]; seen=set()
            for v in t:
                sid=str(v["fileSetName"]); require(sid.startswith("r01006") and sid not in seen,"unexpected Roman dataset")
                seen.add(sid)
                require(int(v["program"])==1006 and str(v["optical_element"]).upper()=="F106","Roman selection mismatch")
                a,d=footprint_center(v["s_region"])
                exposure=float(v["exposure_time"]);require(math.isfinite(exposure) and exposure>0,"invalid exposure")
                note="Commissioning WFI footprint; not object coordinates. "+ "; ".join(
                    k+"="+str(v[k]) for k in ["visit_id","detector","optical_element","productLevel","exposure_start_time","s_region"])
                rows.append(row(sid,sid,dict(ra=a,dec=d,exposure=exposure,distance=None),note))
            raw=table_bytes(t)
            replay=Table.read(raw.decode().splitlines(),format="ascii.ecsv")
            require(len(replay)==len(rows) and all(str(a["fileSetName"])==str(b["fileSetName"]) and str(a["s_region"])==str(b["s_region"]) for a,b in zip(t,replay)),"Roman snapshot replay failed")
            break
        except Exception as e:
            errors.append(dict(mission=mission,error=str(e)[:500]))
    else:
        (rawdir/"failures.json").write_bytes(canonical(errors))
        raise RuntimeError("Roman MAST query failed: "+json.dumps(errors))
    stamp=now()
    receipt=canonical(dict(mission=mission,criteria=criteria,raw_sha256=digest(raw),rows=len(rows),
                           retrieved_utc=stamp,prior_failures=errors))
    (rawdir/"observations.ecsv").write_bytes(raw);(rawdir/"intake.json").write_bytes(receipt)
    # Product inventory is a separate receipt; never claim downloaded image pixels.
    products=m.get_product_list(t[0])
    require(0<len(products)<=256,"Roman product inventory bound")
    (rawdir/"products.ecsv").write_bytes(table_bytes(products))
    src=source(MAST,"Roman WFI program 1006:"+digest(receipt),raw,receipt,"NASA-archive-source-terms",
               "Public commissioning archive; retain attribution and calibration limitations; distribution review before publishing derived media.",
               "NASA Nancy Grace Roman Space Telescope / STScI MAST",stamp)
    return layer("roman-wfi-commissioning","Roman WFI commissioning footprints","ICRS angular footprint centers; no radial distance",
                 dict(ra="deg",dec="deg",exposure="s",distance="pc"),src,
                 "Actual commissioning exposure metadata, not a stellar catalogue or downloaded imagery. Unknown distances remain null.",rows)

def get_roman_sources(limit,rawdir,product=None):
    """Retrieve one public L4 product, preserve photometry and unknown depth."""
    from astroquery.mast import MastMissions
    from astropy.table import Table
    import pyarrow.parquet as pq
    # Reuse commissioning discovery and actual provider product inventory.
    if product is None:
        get_roman(min(limit,128),rawdir)
        t=Table.read((rawdir/"products.ecsv").read_text().splitlines(),format="ascii.ecsv")
        eligible=[v for v in t if str(v["access"])=="PUBLIC" and str(v["file_suffix"])=="_cat"
                  and 0<int(v["size"])<=80_000_000]
        require(eligible,"no public bounded Roman source product")
        product=eligible[0]
    v=product
    require(str(v["access"])=="PUBLIC" and str(v["file_suffix"])=="_cat" and 0<int(v["size"])<=80_000_000,"Roman product policy")
    name=str(v["filename"]);size=int(v["size"])
    require(re.fullmatch(r"r[0-9a-z_]+_cat\.parquet",name) is not None,"unexpected product filename")
    m=MastMissions(mission="roman_wfi")
    try:
        uri=m.get_cloud_uri_map(name)[name]
    except Exception:
        m=MastMissions(mission="roman");uri=m.get_cloud_uri_map(name)[name]
    require(urllib.parse.urlparse(uri).scheme=="https","unexpected product transport")
    with urllib.request.urlopen(uri,timeout=120) as response:
        raw=response.read(80_000_001)
    require(len(raw)==size and raw[:4]==b"PAR1" and raw[-4:]==b"PAR1","product size/format mismatch")
    (rawdir/"sources.parquet").write_bytes(raw)
    pf=pq.ParquetFile(io.BytesIO(raw))
    columns=["label","ra","dec","kron_abmag","kron_abmag_err","warning_flags","image_flags"]
    require(set(columns)<=set(pf.schema_arrow.names),"unexpected Roman source schema")
    total=pf.metadata.num_rows
    require(0<total<=2_000_000,"Roman product row scope")
    stride=max(1,math.ceil(total/limit));rows=[];seen=set();i=-1
    def finite(x):
        return x if x is not None and math.isfinite(float(x)) else None
    for batch in pf.iter_batches(batch_size=8192,columns=columns):
        for x in batch.to_pylist():
            i+=1
            if i%stride:continue
            a,d=finite(x["ra"]),finite(x["dec"])
            if a is None or d is None or not 0<=a<360 or not -90<=d<=90:continue
            label=x["label"]
            require(isinstance(label,int) and label>0 and label not in seen,"invalid Roman source label")
            seen.add(label)
            mag,err=finite(x["kron_abmag"]),finite(x["kron_abmag_err"])
            if err is not None and err<0:err=None
            rows.append(row(name+":"+str(label),"Roman detection "+str(label),
                            dict(ra=a,dec=d,magnitude=mag,magnitude_error=err,
                                 warning_flags=x["warning_flags"],image_flags=x["image_flags"],distance=None),
                            "F106 L4 detection; AB Kron magnitude, quality flags retained; no source classification, depth or crossmatch."))
    require(0<len(rows)<=limit and i+1==total,"Roman source sampling failed")
    stamp=now()
    receipt=canonical(dict(product=name,product_uri=str(v["jdaviz_uri"]),dataset=str(v["dataset"]),
                           bytes=len(raw),raw_sha256=digest(raw),archive_rows=total,sampled_rows=len(rows),
                           stride=stride,retrieved_utc=stamp,columns=columns))
    (rawdir/"sources-intake.json").write_bytes(receipt)
    src=source(MAST,name,raw,receipt,"NASA-archive-source-terms",
               "Public commissioning L4 file; retain attribution, quality flags and commissioning calibration limitations.",
               "NASA Roman / STScI MAST",stamp)
    return layer("roman-wfi-sources","Roman WFI F106 detected sources",
                 "ICRS angular positions; F106 AB magnitude; no radial distances",
                 dict(ra="deg",dec="deg",magnitude="mag",magnitude_error="mag",
                      warning_flags="1",image_flags="1",distance="pc"),src,
                 "Deterministically sampled public L4 detections; not necessarily stars, no distance or physical radius inferred; quality flags retained.",rows)

def publish(d,out,rawdir):
    out.mkdir(parents=True,exist_ok=True)
    mp=out/"manifest.json"
    manifest=json.loads(mp.read_text()) if mp.exists() else dict(schema="possibly.catalogue-manifest.v1",layers=[],holds=[])
    require(not any(x["key"]==d["key"] for x in manifest["layers"]),"layer exists; use a fresh directory")
    entry=write_layer(out,d)
    manifest["layers"].append(entry)
    manifest["holds"]=sorted(set(manifest["holds"]+["No public redistribution clearance; Gaia research only"]))
    tmp=out/".astronomy-manifest.tmp";tmp.write_bytes(canonical(manifest));tmp.replace(mp)
    loaded=load_layer(out,d["key"]);require(loaded==d,"catalogue replay mismatch")
    with Store(rawdir/"verification.sqlite") as store:
        sid=selection(store,loaded,0);audit=store.audit()
    report=dict(status="PASS_LIVE_INTAKE",key=entry["key"],rows=entry["rows"],
                layer_sha256=entry["sha256"],source_sha256=d["source"]["content_sha256"],
                selection_id=sid,audit=audit,files={p.name:digest(p.read_bytes()) for p in rawdir.glob("*.ecsv")})
    (rawdir/"result.json").write_bytes(canonical(report))
    print(json.dumps(report),flush=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("source",choices=["DR3","DR4","Roman","RomanSources"])
    p.add_argument("--limit",type=int,default=1024)
    p.add_argument("--output",type=Path,default=Path("out/astronomy/catalogues"))
    p.add_argument("--evidence",type=Path,default=Path("out/astronomy/evidence"))
    p.add_argument("--acknowledge-noncommercial-research",action="store_true")
    a=p.parse_args()
    require(1<=a.limit<=LIMIT,"row limit")
    require(a.source.startswith("Roman") or a.acknowledge_noncommercial_research,"Gaia noncommercial acknowledgement required")
    rawdir=a.evidence/a.source.lower();rawdir.mkdir(parents=True,exist_ok=False)
    d=(get_roman_sources(a.limit,rawdir) if a.source=="RomanSources" else get_roman(a.limit,rawdir) if a.source=="Roman" else get_gaia(a.source,a.limit,rawdir))
    publish(d,a.output,rawdir)

if __name__=="__main__":
    main()
