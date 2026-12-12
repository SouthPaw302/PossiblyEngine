"""Append bounded disjoint Gaia distance shells and distinct public Roman products."""
import argparse,csv,io,json
from pathlib import Path
from tools.astronomy_intake import (gaia_rows,get_gaia,get_roman,get_roman_sources,
    digest,source,layer,GAIA_COLS,GAIA,now,publish,require)
from tools.provision_gaia_tiles import bounds
from possibly.catalogue import load_layer
from possibly.contract import canonical
from possibly.scientific_store import ScientificStore
QUOTA=2048

def shell_query(release,tile,limit,child=None):
    require(release in ("DR3","DR4") and 1<=limit<=QUOTA,"invalid query")
    lo,hi=bounds(tile,child)
    return (f"SELECT TOP {limit} source_id,ref_epoch,ra,dec,parallax,parallax_error,"
            f"pmra,pmdec,phot_g_mean_mag FROM gaia{release.lower()}.gaia_source "
            f"WHERE source_id >= {lo} AND source_id < {hi} "
            "AND parallax > 2.5 AND parallax <= 5 AND parallax_error > 0 AND parallax > 10 * parallax_error")
def validate_rows(raw,release,tile,limit,child=None):
    lo,hi=bounds(tile,child);rows=gaia_rows(raw,limit,release,2.5)
    require(len(rows)==limit and all(lo<=int(r["id"])<hi and 2.5<float(r["values"]["parallax"])<=5 for r in rows),"shell underfilled or out of scope")
    return sorted(rows,key=lambda r:int(r["id"]))
def replay(rawdir,release,tile,limit,child=None):
    raw=(rawdir/"catalogue.csv").read_bytes();receipt=(rawdir/"intake.json").read_bytes();r=json.loads(receipt)
    require(r["query"]==shell_query(release,tile,limit,child) and r["release"]==release and r["raw_sha256"]==digest(raw) and r["rows"]==limit,"shell receipt mismatch")
    return raw,receipt,r,validate_rows(raw,release,tile,limit,child)
def acquire_part(rawdir,release,tile,limit,child=None):
    rawdir.mkdir(parents=True,exist_ok=True)
    if not ((rawdir/"catalogue.csv").exists() and (rawdir/"intake.json").exists()):
        get_gaia(release,limit,rawdir,shell_query(release,tile,limit,child),2.5,async_first=True)
    return replay(rawdir,release,tile,limit,child)
def combine(rawdir,release,tile):
    records=[];header=None;children=[]
    for child in range(4):
        raw,receipt,r,_=acquire_part(rawdir/f"child-{child}",release,tile,QUOTA//4,child)
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if header is None:header=reader.fieldnames
        require(header==reader.fieldnames,"child schema");records.extend(reader)
        children.append(dict(child=child,rows=QUOTA//4,query=r["query"],endpoint=r["endpoint"],
            transport=r.get("transport","sync"),retrieved_utc=r["retrieved_utc"],raw_sha256=digest(raw),receipt_sha256=digest(receipt)))
    out=io.StringIO(newline="");writer=csv.DictWriter(out,fieldnames=header,lineterminator="\n")
    writer.writeheader();writer.writerows(sorted(records,key=lambda r:int(r["source_id"])))
    raw=out.getvalue().encode();validate_rows(raw,release,tile,QUOTA)
    receipt=canonical(dict(endpoint=GAIA[0],transport="subdivided",release=release,query=shell_query(release,tile,QUOTA),
                           rows=QUOTA,raw_sha256=digest(raw),retrieved_utc=now(),children=children))
    (rawdir/"catalogue.csv").write_bytes(raw);(rawdir/"intake.json").write_bytes(receipt)
def gaia(release,out,evidence,tiles):
    for tile in tiles:
        key=f"gaia-{release.lower()}-tile-{tile:02}-shell-01";rawdir=evidence/key
        if (out/(key+".json")).exists():
            d=load_layer(out,key);raw,receipt,_,rows=replay(rawdir,release,tile,QUOTA)
            require(d["rows"]==rows and d["source"]["content_sha256"]==digest(raw) and d["source"]["artifact_sha256"]==digest(receipt),"resumed layer mismatch")
            continue
        rawdir.mkdir(parents=True,exist_ok=True)
        try:raw,receipt,r,rows=acquire_part(rawdir,release,tile,QUOTA)
        except (RuntimeError,ValueError):
            combine(rawdir,release,tile);raw,receipt,r,rows=replay(rawdir,release,tile,QUOTA)
        if r.get("children"):
            child_rows=[]
            for child in r["children"]:
                cr,rc,_,rr=replay(rawdir/f"child-{child['child']}",release,tile,QUOTA//4,child["child"])
                require(digest(cr)==child["raw_sha256"] and digest(rc)==child["receipt_sha256"],"child digest mismatch")
                child_rows.extend(rr)
            require(sorted(child_rows,key=lambda v:int(v["id"]))==rows,"child replay mismatch")
        src=source(r["endpoint"],release+":"+digest(receipt),raw,receipt,"CC-BY-NC-3.0-IGO",
                   "Noncommercial research only; ESA authorization for commercial use; https://www.cosmos.esa.int/web/gaia/credit-and-acknowledgement",
                   "ESA Gaia / DPAC",r["retrieved_utc"])
        d=layer(key,f"Gaia {release} region {tile:02} (200–400 pc sample)","ICRS barycentric astrometry; reference epoch per row; derived Cartesian parsecs",GAIA_COLS,src,
                "Disjoint bounded high-SNR parallax shell 2.5 < parallax <= 5 mas; inverse-parallax estimated distance 200–400 pc; no completeness claim.",rows)
        publish(d,out,rawdir)
    print("PASS_GAIA_SHELL",release,len(tiles),len(tiles)*QUOTA,flush=True)

def roman(db,out,evidence,count=2):
    from astroquery.mast import MastMissions
    from astropy.table import Table
    with ScientificStore(db,create=False) as s:
        old={json.loads(raw)["source"]["revision"] for raw, in s.db.execute("SELECT data FROM revisions WHERE layer_key LIKE 'roman-wfi-sources%'")}
    discovery=evidence/"discovery";discovery.mkdir(parents=True,exist_ok=True)
    if not (discovery/"observations.ecsv").exists():get_roman(128,discovery)
    obs=Table.read((discovery/"observations.ecsv").read_text().splitlines(),format="ascii.ecsv")
    receipt=json.loads((discovery/"intake.json").read_text())
    mission=MastMissions(mission=receipt["mission"])
    selected={};scanned=0
    for v in obs[:32]:
        products=mission.get_product_list(v);scanned+=1
        for p in products:
            name=str(p["filename"])
            if (name not in old and name not in selected and str(p["access"])=="PUBLIC"
                    and str(p["file_suffix"])=="_cat" and 0<int(p["size"])<=80_000_000):
                selected[name]=p
        if len(selected)>=count:break
    require(len(selected)>=count,"insufficient distinct bounded public Roman products")
    for name,product in list(sorted(selected.items()))[:count]:
        key="roman-wfi-sources-p"+digest(name.encode())[:12];rawdir=evidence/key
        if (out/(key+".json")).exists():
            d=load_layer(out,key)
            require(d["source"]["revision"]==name and digest((rawdir/"sources.parquet").read_bytes())==d["source"]["content_sha256"] and digest((rawdir/"sources-intake.json").read_bytes())==d["source"]["artifact_sha256"],"Roman resume mismatch")
            continue
        rawdir.mkdir(parents=True,exist_ok=True)
        d=get_roman_sources(4096,rawdir,product=product);d["key"]=key;d["title"]="Roman F106 detections: "+name
        require(d["source"]["revision"]==name and name not in old,"Roman product collision")
        publish(d,out,rawdir)
    print("PASS_ROMAN_EXPANSION",count,"observations_scanned",scanned,flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);p.add_argument("--evidence",type=Path,required=True)
    sub=p.add_subparsers(dest="command",required=True)
    g=sub.add_parser("gaia");g.add_argument("--release",choices=["DR3","DR4"],required=True);g.add_argument("--tiles",type=int,nargs="+",default=list(range(12)));g.add_argument("--acknowledge-noncommercial-research",required=True,action="store_true")
    r=sub.add_parser("roman");r.add_argument("--db",type=Path,required=True)
    a=p.parse_args()
    if a.command=="gaia":
        require(len(a.tiles)==len(set(a.tiles)),"duplicate tile");gaia(a.release,a.output,a.evidence,a.tiles)
    else:roman(a.db,a.output,a.evidence)
if __name__=="__main__":main()
