"""Use the already-pinned Nemotron CPU server, verify three structured proposals."""
import json
from pathlib import Path
from possibly.inverse import reconstruct
from possibly.possibility_intelligence import advise
def main():
    cases=[]
    for model,obs in [("artifact",[]),("stellar",[dict(variable="parallax",value="25",kind="exact",sigma=None)]),("molecule",[dict(variable=n,value="3",kind="exact",sigma=None) for n in ("range_a2","range_b2","range_c2")])]:
        q=reconstruct(model,obs)
        ref=dict(observations=q["observation_log"],candidate=q["selected_index"],state_id=q["state_id"],candidate_id=q["selected_id"])
        a=advise(model,ref,"What should I do next?","nemotron")
        cases.append(dict(model=model,mode=a["mode"],context=a["context"],recommendation=a["recommendation"],provider_status=a.get("provider_status")))
    report=dict(cases=cases,passed=sum(x["mode"]=="model-verified-proposal" for x in cases))
    Path("inverse-guide-proof.json").write_text(json.dumps(report,indent=2))
    print(report)
    assert report["passed"]==len(cases),"Nemotron inverse proposal qualification failed"
if __name__=="__main__":main()
