"""Render actual synthetic inverse geometry through the pinned GodRender bridge."""
import argparse
from pathlib import Path
from possibly.inverse import reconstruct
from possibly.atlas_cinema import render
from possibly.contract import canonical,hash_bytes
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--godot",required=True)
    p.add_argument("--godrender",required=True,type=Path)
    a=p.parse_args()
    q=reconstruct("stellar",[dict(variable="parallax",value="25",kind="stddev",sigma="5")],candidate=3)
    g=q["geometry"]
    assert q["selected"] and sum(bool(x["selected"]) for x in g["points"])==1
    d=hash_bytes(canonical({"state_id":q["state_id"],"receipt_id":q["receipt_id"]}))
    scene=dict(schema="possibly.atlas-cinema.v1",key="inverse-stellar",candidate=3,record_id=q["state_id"],title=q["title"],origin="synthetic",kind="cartesian",presentation_profile="stellar",surface=None,points=g["points"],lines=g["lines"],source=dict(content_sha256=d),layer_sha256=d,limitations=q["limitations"],frame="synthetic radial display",display="Calculated alternatives; artistic soundscape")
    print(render(scene,a.out,a.godot,a.godrender,resolution=(1920,1080)))
if __name__=="__main__":main()
