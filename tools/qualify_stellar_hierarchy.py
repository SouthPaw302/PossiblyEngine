"""Verify all 24 active root samples and independent source-ID page replay."""
import argparse,json
from pathlib import Path
from possibly.scientific_store import ScientificStore
from possibly.stellar_hierarchy import page,node_for
from possibly.catalogue import load_layer
from possibly.stellar_stream import neighborhood
from possibly.contract import check
def qualify(db,views):
    with ScientificStore(db,create=False) as s:
        proof=s.audit();bundle=s.snapshot(views);roots=0;rows=0;pages=0
        for release in ("DR3","DR4"):
            for tile in range(12):
                d=load_layer(bundle,f"gaia-{release.lower()}-tile-{tile:02}")
                expected=[r["id"] for r in d["rows"]]
                check(len(expected)==2048,"tile quota not met")
                cursor=None;seen=[]
                while True:
                    r=page(s,release,0,tile,768,cursor,expected_manifest=proof["manifest_sha256"])
                    check(r["sample_rows"]==2048 and r["base_regions_sampled"]==12,"incomplete base coverage")
                    check(sum(c["sample_rows"] for c in r["children"])==2048,"child mismatch")
                    for p in r["points"]:
                        check(d["rows"][p["candidate"]]["id"]==p["id"],"page selection mismatch")
                    seen.extend(p["id"] for p in r["points"]);pages+=1
                    cursor=r["next_cursor"]
                    if cursor is None:break
                    check(pages<=96,"nonterminating pagination")
                check(seen==expected,"lost, duplicated or reordered record")
                for child in range(4):
                    r=page(s,release,1,tile*4+child,1)
                    check(r["sample_rows"]==sum(node_for(sid,1)==tile*4+child for sid in expected),"nested child mismatch")
                roots+=1;rows+=len(seen)
            r=neighborhood(bundle,release,[0,0,0],200)
            check(r["tiles"]==12 and r["loaded_rows"]==24576 and r["displayed"]==768,"flight coverage")
        return {**proof,"status":"PASS_ALL_SKY_SAMPLES","root_regions":roots,"tiled_rows":rows,"root_pages":pages}
def main():
    p=argparse.ArgumentParser();p.add_argument("db",type=Path);p.add_argument("views",type=Path)
    a=p.parse_args();print(json.dumps(qualify(a.db,a.views),sort_keys=True))
if __name__=="__main__":main()
