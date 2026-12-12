"""Explicit noncommercial, resumable Gaia sky-tile acquisition. No bulk public upload."""
import argparse,json,tempfile
from tools.astronomy_intake import gaia_rows,digest,source,layer,GAIA_COLS
from possibly.contract import canonical
from pathlib import Path
from tools.astronomy_intake import get_gaia, require, publish
from possibly.catalogue import load_layer

# Gaia source_id encodes HEALPix NESTED level 12 in its high bits.
# The 12 base pixels each occupy a disjoint interval of width 2**59.
WIDTH=1<<59
TILE_LIMIT=2048
def tile_query(release,tile,limit):
    require(release in ("DR3","DR4") and 0<=tile<12 and 1<=limit<=TILE_LIMIT,"invalid tile scope")
    lo,hi=tile*WIDTH,(tile+1)*WIDTH
    return (f"SELECT TOP {limit} source_id,ref_epoch,ra,dec,parallax,parallax_error,"
            f"pmra,pmdec,phot_g_mean_mag FROM gaia{release.lower()}.gaia_source "
            f"WHERE source_id >= {lo} AND source_id < {hi} "
            "AND parallax > 5 AND parallax_error > 0 AND parallax > 10 * parallax_error "
            "ORDER BY source_id")

def verify_partition(d,tile,limit):
    ids=[int(r["id"]) for r in d["rows"]]
    require(0<len(ids)<=limit and ids==sorted(set(ids)),"partition order/uniqueness")
    require(all(tile*WIDTH<=i<(tile+1)*WIDTH for i in ids),"source outside partition")

def acquire(release,tile,limit,out,evidence):
    key=f"gaia-{release.lower()}-tile-{tile:02}"
    rawdir=evidence/key
    if (out/(key+".json")).exists():
        d=load_layer(out,key);verify_partition(d,tile,TILE_LIMIT)
        print("RESUME_VERIFIED_TILE",key,len(d["rows"]),flush=True)
        return
    rawdir.mkdir(parents=True,exist_ok=True)
    query=tile_query(release,tile,limit)
    raw_path=rawdir/"catalogue.csv";receipt_path=rawdir/"intake.json"
    if raw_path.exists() and receipt_path.exists():
        raw=raw_path.read_bytes();receipt=receipt_path.read_bytes();r=json.loads(receipt)
        require(r["query"]==query and r["release"]==release and r["raw_sha256"]==digest(raw),"raw replay mismatch")
        rows=gaia_rows(raw,limit,release,5)
        require(len(rows)==r["rows"],"raw replay count mismatch")
        src=source(r["endpoint"],release+":"+digest(query.encode()),raw,receipt,"CC-BY-NC-3.0-IGO",
                   "Noncommercial research only; ESA authorization for commercial use; https://www.cosmos.esa.int/web/gaia/credit-and-acknowledgement",
                   "ESA Gaia / DPAC",r["retrieved_utc"])
        d=layer(key,key,"ICRS barycentric astrometry; reference epoch per row; derived Cartesian parsecs",GAIA_COLS,src,"Bounded sample",rows)
    else:
        with tempfile.TemporaryDirectory(dir=rawdir,prefix="attempt-") as tmp:
            stage=Path(tmp)
            try:d=get_gaia(release,limit,stage,query,5,async_first=True)
            finally:
                for p in stage.iterdir():
                    if p.is_file():p.replace(rawdir/p.name)
    verify_partition(d,tile,limit)
    d["key"]=key
    d["title"]=f"Gaia {release} sky tile {tile:02} (within estimated 200 pc)"
    d["limitations"]="Bounded ordered high-SNR sample in one HEALPix base pixel; approximate inverse-parallax distances within 200 pc; may be truncated, not a census."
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
