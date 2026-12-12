"""Owner-operated persistent scientific database, never uploaded by default."""
import argparse,json
from pathlib import Path
from possibly.scientific_store import ScientificStore
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,required=True)
    p.add_argument("--acknowledge-private-research",action="store_true",required=True)
    sub=p.add_subparsers(dest="command",required=True)
    i=sub.add_parser("ingest");i.add_argument("bundle",type=Path);i.add_argument("--activate-new-revision",action="store_true")
    a=sub.add_parser("attach");a.add_argument("key");a.add_argument("evidence",type=Path)
    sub.add_parser("audit");sub.add_parser("summary")
    s=sub.add_parser("snapshot");s.add_argument("root",type=Path)
    b=sub.add_parser("backup");b.add_argument("destination",type=Path)
    args=p.parse_args()
    with ScientificStore(args.db,create=args.command=="ingest") as store:
        if args.command=="ingest":r=store.ingest(args.bundle,activate_new_revision=args.activate_new_revision)
        elif args.command=="attach":r=store.attach_astronomy(args.key,args.evidence)
        elif args.command=="snapshot":r={"snapshot":str(store.snapshot(args.root))}
        elif args.command=="backup":r={"backup":str(store.backup(args.destination))}
        elif args.command=="audit":r=store.audit()
        else:r=store.summary()
    print(json.dumps(r,sort_keys=True),flush=True)
if __name__=="__main__":main()
