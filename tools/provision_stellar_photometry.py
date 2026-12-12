"""Bounded release-specific BP/RP retrieval for existing source IDs only."""
import argparse,json,urllib.parse,urllib.request
from pathlib import Path
from possibly.catalogue import load_layer
from possibly.contract import check,hash_bytes,canonical,parse
from possibly.stellar_reconstruction import lookup_query,photometry
from tools.astronomy_intake import GAIA,now
from tools.gaia_tap import async_csv
def provision(bundle,out):
    out.mkdir(mode=0o700,parents=True,exist_ok=True)
    raw_manifest=(bundle/"manifest.json").read_bytes();m=parse(raw_manifest);receipts=[]
    for release in ("DR3","DR4"):
        ids=[]
        # Eight deterministic rows per each of 12 near-region tiles.
        for tile in range(12):
            d=load_layer(bundle,f"gaia-{release.lower()}-tile-{tile:02}")
            ids.extend(r["id"] for r in d["rows"][::256][:8])
        check(len(ids)==96 and len(set(ids))==96,"missing bounded source selection")
        query=lookup_query(release,ids)
        try:raw=async_csv(GAIA[0],query)
        except (OSError,ValueError,RuntimeError):
            body=urllib.parse.urlencode(dict(REQUEST="doQuery",LANG="ADQL",FORMAT="csv",QUERY=query)).encode()
            with urllib.request.urlopen(urllib.request.Request(GAIA[0],data=body),timeout=100) as r:raw=r.read(1_000_001)
        check(len(raw)<=1_000_000,"photometry bound")
        parsed=photometry(raw,set(ids));colors=sum(v["bp_rp"] is not None for v in parsed.values())
        check(colors>0,"no measured colors returned")
        (out/(release.lower()+".csv")).write_bytes(raw)
        receipts.append(dict(release=release,endpoint=GAIA[0],requested_ids=ids,query=query,raw_sha256=hash_bytes(raw),returned=len(parsed),colors=colors,retrieved_utc=now()))
    (out/"manifest.json").write_bytes(canonical(dict(schema="possibly.stellar-photometry.v1",catalogue_manifest_sha256=hash_bytes(raw_manifest),releases=receipts)))
    print("PASS_BOUNDED_PHOTOMETRY",[(r["release"],r["returned"],r["colors"]) for r in receipts])
def main():
    p=argparse.ArgumentParser();p.add_argument("bundle",type=Path);p.add_argument("out",type=Path);p.add_argument("--acknowledge-noncommercial-research",action="store_true",required=True);a=p.parse_args();provision(a.bundle,a.out)
if __name__=="__main__":main()
