"""Explicit noncommercial, resumable Gaia sky-tile acquisition. No bulk public upload."""
import argparse,csv,io,json,tempfile
from tools.astronomy_intake import gaia_rows,digest,source,layer,GAIA_COLS,now,GAIA
from possibly.contract import canonical
from pathlib import Path
from tools.astronomy_intake import get_gaia, require, publish
from possibly.catalogue import load_layer

# Gaia source_id encodes HEALPix NESTED level 12 in its high bits.
# The 12 base pixels each occupy a disjoint interval of width 2**59.
WIDTH=1<<59
TILE_LIMIT=2048
HARD_TILES={3,7,9,10}
CHILDREN=4
def bounds(tile,child=None):
    require(0<=tile<12 and (child is None or 0<=child<CHILDREN),"invalid HEALPix partition")
    if child is None:return tile*WIDTH,(tile+1)*WIDTH
    lo=tile*WIDTH+child*(WIDTH//CHILDREN)
    return lo,lo+WIDTH//CHILDREN

def tile_query(release,tile,limit,child=None):
    require(release in ("DR3","DR4") and 1<=limit<=TILE_LIMIT,"invalid tile scope")
    lo,hi=bounds(tile,child)
    # Unordered bounded child query avoids sorting a huge archive partition.
    # Canonical source-ID ordering is applied locally before publication.
    order=" ORDER BY source_id" if child is None else ""
    return (f"SELECT TOP {limit} source_id,ref_epoch,ra,dec,parallax,parallax_error,"
            f"pmra,pmdec,phot_g_mean_mag FROM gaia{release.lower()}.gaia_source "
            f"WHERE source_id >= {lo} AND source_id < {hi} "
            "AND parallax > 5 AND parallax_error > 0 AND parallax > 10 * parallax_error"+order)

def child_plan(limit):
    require(1<=limit<=TILE_LIMIT,"invalid child quota")
    return [(i,limit//CHILDREN+(i<limit%CHILDREN)) for i in range(CHILDREN)
            if limit//CHILDREN+(i<limit%CHILDREN)>0]

def checked_raw(directory,release,query,limit,lo,hi):
    raw=(directory/"catalogue.csv").read_bytes()
    receipt=(directory/"intake.json").read_bytes()
    r=json.loads(receipt)
    require(r["query"]==query and r["release"]==release and r["raw_sha256"]==digest(raw),"raw replay mismatch")
    rows=gaia_rows(raw,limit,release,5)
    require(len(rows)==r["rows"] and all(lo<=int(v["id"])<hi for v in rows),"raw partition mismatch")
    return raw,receipt,r,rows

def combine_children(rawdir,release,tile,limit):
    """Reconstruct parent entirely from independently checked archived child bytes."""
    children=[];records=[];header=None;ids=set()
    for child,quota in child_plan(limit):
        lo,hi=bounds(tile,child)
        raw,receipt,r,rows=checked_raw(rawdir/f"child-{child}",release,tile_query(release,tile,quota,child),quota,lo,hi)
        require(len(rows)==quota,"underfilled child: no full quota qualification")
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if header is None:header=reader.fieldnames
        require(reader.fieldnames==header,"child CSV schema mismatch")
        for record in reader:
            sid=int(record["source_id"])
            require(sid not in ids,"duplicate across children")
            ids.add(sid);records.append(record)
        children.append(dict(child=child,quota=quota,rows=len(rows),query=r["query"],endpoint=r["endpoint"],
                             transport=r.get("transport","sync"),retrieved_utc=r["retrieved_utc"],
                             raw_sha256=digest(raw),receipt_sha256=digest(receipt)))
    require(len(records)==limit,"underfilled parent")
    output=io.StringIO(newline="")
    writer=csv.DictWriter(output,fieldnames=header,lineterminator="\n")
    writer.writeheader()
    writer.writerows(sorted(records,key=lambda r:int(r["source_id"])))
    return output.getvalue().encode(),children

def acquire_children(rawdir,release,tile,limit):
    for child,quota in child_plan(limit):
        d=rawdir/f"child-{child}"
        d.mkdir(exist_ok=True)
        query=tile_query(release,tile,quota,child)
        if not ((d/"catalogue.csv").exists() and (d/"intake.json").exists()):
            get_gaia(release,quota,d,query,5,async_first=True)
        _,_,_,rows=checked_raw(d,release,query,quota,*bounds(tile,child))
        require(len(rows)==quota,"underfilled child")
    raw,children=combine_children(rawdir,release,tile,limit)
    receipt=canonical(dict(endpoint=GAIA[0],transport="subdivided",query=tile_query(release,tile,limit),
                           release=release,raw_sha256=digest(raw),rows=limit,retrieved_utc=now(),children=children))
    (rawdir/"catalogue.csv").write_bytes(raw)
    (rawdir/"intake.json").write_bytes(receipt)
    print("PASS_CHILD_PARTITIONS",release,tile,len(children),limit,flush=True)

def replay_parent(rawdir,release,tile,limit):
    raw,receipt,r,rows=checked_raw(rawdir,release,tile_query(release,tile,limit),limit,*bounds(tile))
    if r.get("transport")=="subdivided":
        replay,children=combine_children(rawdir,release,tile,limit)
        require(raw==replay and r["children"]==children,"child aggregate replay mismatch")
    src=source(r["endpoint"],release+":"+digest(receipt),raw,receipt,"CC-BY-NC-3.0-IGO",
               "Noncommercial research only; ESA authorization for commercial use; https://www.cosmos.esa.int/web/gaia/credit-and-acknowledgement",
               "ESA Gaia / DPAC",r["retrieved_utc"])
    return layer("gaia-"+release.lower(),"Gaia sample","ICRS barycentric astrometry; reference epoch per row; derived Cartesian parsecs",GAIA_COLS,src,"Bounded sample",rows)


def verify_partition(d,tile,limit):
    ids=[int(r["id"]) for r in d["rows"]]
    require(0<len(ids)<=limit and ids==sorted(set(ids)),"partition order/uniqueness")
    require(all(tile*WIDTH<=i<(tile+1)*WIDTH for i in ids),"source outside partition")

def acquire(release,tile,limit,out,evidence):
    key=f"gaia-{release.lower()}-tile-{tile:02}"
    rawdir=evidence/key
    if (out/(key+".json")).exists():
        d=load_layer(out,key);verify_partition(d,tile,TILE_LIMIT)
        require(len(d["rows"])==limit,"existing tile quota differs")
        print("RESUME_VERIFIED_TILE",key,len(d["rows"]),flush=True)
        return
    rawdir.mkdir(parents=True,exist_ok=True)
    query=tile_query(release,tile,limit)
    raw_path=rawdir/"catalogue.csv";receipt_path=rawdir/"intake.json"
    if not (raw_path.exists() and receipt_path.exists()):
        if tile in HARD_TILES:
            acquire_children(rawdir,release,tile,limit)
        else:
            try:
                get_gaia(release,limit,rawdir,query,5,async_first=True)
            except RuntimeError:
                acquire_children(rawdir,release,tile,limit)
    d=replay_parent(rawdir,release,tile,limit)
    require(len(d["rows"])==limit,"underfilled tile")
    verify_partition(d,tile,limit)
    d["key"]=key
    d["title"]=f"Gaia {release} sky tile {tile:02} (within estimated 200 pc)"
    d["limitations"]="Bounded high-SNR sample in one HEALPix base pixel, direct or locally sorted child queries; approximate inverse-parallax distances within 200 pc; may be truncated, not a census."
    publish(d,out,rawdir)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--release",choices=["DR3","DR4"],required=True)
    p.add_argument("--tiles",type=int,nargs="+",required=True)
    p.add_argument("--limit",type=int,default=TILE_LIMIT)
    p.add_argument("--allow-partial",action="store_true")
    p.add_argument("--output",type=Path,default=Path("out/catalogues"))
    p.add_argument("--evidence",type=Path,default=Path("out/gaia-tiles/evidence"))
    p.add_argument("--acknowledge-noncommercial-research",action="store_true",required=True)
    a=p.parse_args()
    require(len(set(a.tiles))==len(a.tiles),"duplicate tile request")
    for tile in a.tiles:tile_query(a.release,tile,a.limit)
    passed=[];failed=[]
    for tile in a.tiles:
        try:
            acquire(a.release,tile,a.limit,a.output,a.evidence);passed.append(tile)
        except (OSError,ValueError,RuntimeError,KeyError) as exc:
            failed.append(dict(tile=tile,error=str(exc)[:500]))
            print("TILE_FAILED",tile,str(exc)[:500],flush=True)
    report=dict(release=a.release,requested=a.tiles,passed=passed,failed=failed,status="PARTIAL" if failed else "COMPLETE")
    a.evidence.mkdir(parents=True,exist_ok=True)
    (a.evidence/"partition-summary.json").write_bytes(canonical(report))
    print(json.dumps(report),flush=True)
    if failed and not a.allow_partial:raise SystemExit(1)
if __name__=="__main__":main()
