"""Qualify the existing owner-authorized cabin without logging credentials."""
import json,os,time
from pathlib import Path
from possibly.mesh_bridge import configured,health,distributed_proof
from possibly.inverse import reconstruct
from possibly.possibility_intelligence import advise,mesh_result
def main():
    result={"status":"NOT_CONFIGURED","health":None,"distributed_verified":False}
    dest=Path("out/mesh-live-proof.json");dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        if not configured():
            print("BLOCKED: No existing owner access token is configured in this runner.")
            return
        result["health"]=health()
        q=reconstruct("artifact")
        ref=dict(observations=q["observation_log"],candidate=q["selected_index"],state_id=q["state_id"],candidate_id=q["selected_id"])
        r=advise("artifact",ref,"Compare the alternative configurations and next reading.","mesh")
        if r["mode"]!="mesh-pending":raise RuntimeError("Existing cabin did not accept request")
        result["request_id"]=r["request_id"]
        result["status"]="SUBMITTED"
        deadline=time.monotonic()+1200
        while time.monotonic()<deadline:
            final=mesh_result("artifact",ref,r["request_id"])
            if final.get("mode")=="mesh-verified-proposal":
                result.update(final)
                if not final["distributed_verified"]:raise RuntimeError("Model proposal did not prove distributed execution")
                result["status"]="PASS_LIVE_NEURALMESH";return
            time.sleep(10)
        raise RuntimeError("Remote mesh did not complete within qualification budget")
    except Exception as exc:
        result["status"]="FAILED_OR_UNAVAILABLE"
        result["error_type"]=type(exc).__name__
        raise SystemExit(1)
    finally:
        dest.write_text(json.dumps(result,indent=2));print(json.dumps(result))
if __name__=="__main__":main()
