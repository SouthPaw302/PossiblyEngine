"""Real authenticated NeuralMesh catalogue benchmark; never fabricates a worker result."""
import argparse,json,os,time
from pathlib import Path
from possibly.catalogue import load_layer
from possibly.mesh_bridge import configured,submit_catalogue,catalogue_status,distributed_proof
def main():
    p=argparse.ArgumentParser();p.add_argument("--catalogues",type=Path,required=True);a=p.parse_args()
    if not configured():
        print("BLOCKED: configure owner-authorized POSSIBLY_MESH_URL and POSSIBLY_MESH_TOKEN")
        raise SystemExit(2)
    os.environ["POSSIBLY_MESH_CATALOGUE_CC0"]="1"
    layer=load_layer(a.catalogues,"pbdb-cetacea")
    request=submit_catalogue("Explain the geological age bounds of this fossil record and why they do not prove a species lifetime.",layer,0)
    deadline=time.monotonic()+1200
    while time.monotonic()<deadline:
        result=catalogue_status(request["request_id"],layer,0)
        if result["mode"]!="catalogue-mesh":
            proof={"status":"PASS_DISTRIBUTED_CATALOGUE" if distributed_proof(result) and result.get("model_fact_check")=="exact match" else "FAIL_DISTRIBUTED_CATALOGUE","run_id":result.get("run_id"),"execution":result.get("execution"),"fact_check":result.get("model_fact_check")}
            Path("mesh-catalogue-proof.json").write_text(json.dumps(proof,indent=2))
            print(json.dumps(proof))
            if proof["status"].startswith("FAIL"):raise SystemExit(1)
            return
        time.sleep(10)
    raise SystemExit("NeuralMesh request exceeded verification deadline")
if __name__=="__main__":main()
