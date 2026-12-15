"""Explicit local research render; invoke with a verified GodRender checkout."""
import argparse,json
from pathlib import Path
from possibly.atlas_cinema import snapshot,render
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--catalogues",type=Path,required=True)
    p.add_argument("--key",required=True)
    p.add_argument("--candidate",type=int,default=0)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--godot",required=True)
    p.add_argument("--godrender",type=Path,required=True)
    p.add_argument("--redact-log",action="store_true")
    p.add_argument("--hd",action="store_true",help="Native 1920x1080 capture, no upscale")
    a=p.parse_args()
    result=render(snapshot(a.catalogues,a.key,a.candidate),a.out,a.godot,a.godrender,resolution=(1920,1080) if a.hd else (640,360))
    print(json.dumps({k:v for k,v in result.items() if not a.redact_log or k not in ("record_id","key")},sort_keys=True))
if __name__=="__main__":main()
