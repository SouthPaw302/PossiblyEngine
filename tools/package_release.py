"""Deterministic source-only candidate package. No third-party data or runtime bundled."""
import hashlib,json,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FILES=[
    "README.md","docs/STATE_EVIDENCE.md","docs/SOLVER_API.md","docs/NAVIGATOR.md","docs/DOMAIN_ADAPTERS.md","docs/RELEASE_CANDIDATE.md",
    "possibly/__init__.py","possibly/contract.py","possibly/store.py","possibly/migration.py","possibly/solver.py","possibly/navigator.py","possibly/catalogue.py",
    "navigator/project.godot","navigator/main.tscn","navigator/navigator.gd",
    "research/worlds/world.py","research/math/fixture.py","research/navigation/fixture.py","research/generation/fixture.py",
    "tests/__init__.py","tests/test_contract.py","tests/test_solver.py","tests/test_navigator.py",
    "tools/__init__.py","tools/navigator_bridge.py","tools/verify_solver.py","tools/verify_contract.py","tools/verify_navigator.py",
    "release/requirements.txt","release/launch.sh","release/launch.ps1","release/validate.py",
]
def sha(b):return hashlib.sha256(b).hexdigest()
def build(path):
    commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    members={}
    for name in sorted(FILES):
        raw=subprocess.check_output(["git","show",commit+":"+name],cwd=ROOT)
        members[name]=raw
    manifest={"schema":"possibly.release-candidate.v1","commit":commit,"status":"RESEARCH_SOURCE_CANDIDATE_NOT_PUBLIC_RELEASE","files":{k:sha(v) for k,v in members.items()},"holds":["project license unselected","no bundled datasets, weights or native runtime","no production deployment approval","Gaia noncommercial research only"]}
    members["PACKAGE-MANIFEST.json"]=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
    path.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(members.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.create_system=3
            info.external_attr=(0o100755 if name.endswith(".sh") else 0o100644)<<16
            z.writestr(info,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    return {"commit":commit,"files":len(members),"bytes":path.stat().st_size,"sha256":sha(path.read_bytes())}
def verify_extract(path,directory):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        assert len(names)==len(set(names)) and set(names)==set(FILES+["PACKAGE-MANIFEST.json"])
        m=json.loads(z.read("PACKAGE-MANIFEST.json"))
        assert set(m["files"])==set(FILES)
        for name,h in m["files"].items():assert sha(z.read(name))==h
        z.extractall(directory)
if __name__=="__main__":
    out=Path("out/release");out.mkdir(parents=True,exist_ok=True)
    a=build(out/"PossiblyEngine-source-rc.zip");b=build(out/"replay.zip")
    assert a==b and (out/"PossiblyEngine-source-rc.zip").read_bytes()==(out/"replay.zip").read_bytes()
    (out/"replay.zip").unlink()
    verify_extract(out/"PossiblyEngine-source-rc.zip",out/"clean extraction")
    (out/"package-result.json").write_text(json.dumps({"status":"PASS_REPRODUCIBLE_SOURCE_PACKAGE",**a},indent=2)+"\n")
    print("RELEASE_PACKAGE "+json.dumps(a),flush=True)
