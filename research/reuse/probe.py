"""Read-only portability probes of owner public source, pinned by commit and blob SHA."""
import hashlib, importlib.util, json, os, pathlib, subprocess, sys, tempfile, urllib.request
ROOT=pathlib.Path(__file__).parent
REG=json.loads((ROOT/"registry.json").read_text())["records"]
def load(path,name):
 spec=importlib.util.spec_from_file_location(name,path)
 mod=importlib.util.module_from_spec(spec);sys.modules[name]=mod;spec.loader.exec_module(mod)
 return mod
def expect_error(f,kind=ValueError):
 try:f()
 except kind:return
 raise AssertionError("expected rejection")
def main():
 results=[]
 with tempfile.TemporaryDirectory() as tmp:
  root=pathlib.Path(tmp)
  for record in REG:
   url=f'https://raw.githubusercontent.com/{record["repository"]}/{record["revision"]}/{record["path"]}'
   with urllib.request.urlopen(url,timeout=25) as f:raw=f.read(2_000_001)
   assert len(raw)==record["bytes"] and len(raw)<=2_000_000
   sha=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
   assert sha==record["git_blob_sha1"],record["path"]
   dest=root/record["repository"].split("/")[-1]/record["path"];dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
  g=root/"GodRender"
  shard=load(g/"scripts/plan_render_shards.py","shard")
  for n in [1,8,9,41,1000]:
   for width in [1,8,64]:shard.validate_plan(shard.plan_shards(n,width),n)
  expect_error(lambda:shard.plan_shards(0))
  expect_error(lambda:shard.validate_plan({"include":[{"shard":0,"start":0,"end":2},{"shard":1,"start":1,"end":4}]},4))
  results.append({"module":"GodRender shard planning","cases":17,"passed":True})
  reg=load(g/"general/reusable/tools/model_registry.py","modelreg")
  fixture=root/"fixture";fixture.mkdir();(fixture/"worker.py").write_text("# synthetic fixture\n")
  def row(id,source,**more):return dict(id=id,source=source,enabled=True,runtime="repo_python",capability="test",**more)
  rr=reg.ModelRegistry({"schema":reg.REGISTRY_SCHEMA,"models":[row("missing","absent.py",fallback="good"),row("good","worker.py"),row("escape","../outside.py"),row("loop","absent.py",fallback="loop")]},repo_root=fixture)
  answer=rr.resolve("missing");assert answer.available and answer.used_fallback and answer.resolved=="good"
  assert not rr.resolve("escape").available
  expect_error(lambda:rr.resolve("loop"),reg.RegistryError)
  expect_error(lambda:rr.resolve("unknown"),reg.RegistryError)
  results.append({"module":"GodRender model registry","cases":4,"passed":True})
  fx=load(g/"general/reusable/fx_v2/fx_resolver.py","fx")
  regfile=fixture/"registry.json";recipefile=fixture/"recipes.json"
  regfile.write_text(json.dumps({"effects":{"FX2-FIRE-001":{"gate_status":"approved"},"FX2-FIRE-002":{"gate_status":"proof_required"},"FX2-LIGHT-023":{"gate_status":"rejected"}}}))
  recipefile.write_text(json.dumps({"recipes":[]}))
  a=fx.resolve({"tags":["fire"]},regfile,recipefile)
  assert [x["id"] for x in a["effects"]]==["FX2-FIRE-001"]
  b=fx.resolve({"tags":["fire","no_fire"]},regfile,recipefile);assert not b["effects"]
  c=fx.resolve({"tags":["fire"]},regfile,recipefile,allow_proof_required=True);assert c["requires_proof"] and len(c["effects"])==2
  assert a==fx.resolve({"tags":["fire"]},regfile,recipefile)
  results.append({"module":"GodRender FX resolver","cases":4,"passed":True,"fixture":"synthetic registry only"})
  # Execute Node in temporary workspace: no npm packages, no live memory, no model calls.
  node=subprocess.run(["node",str(ROOT/"probe_lume.cjs"),str(root/"Lume"),str(fixture)],check=True,capture_output=True,text=True)
  results.extend(json.loads(node.stdout))
  a=root/"Alchul/godot/tools/m11_t16_evolutionary_models.py"
  run=subprocess.run([sys.executable,str(a),"--check"],check=True,capture_output=True,text=True)
  assert "72 sensitivity replicates" in run.stdout
  results.append({"module":"Alchul morphometric scenario","cases":1,"passed":True,"scope":"3 fictional 43-bone scenarios; 72 sensitivity replicates; not biology validation"})
  assert all(x["passed"] for x in results)
  out={"source_records_verified":len(REG),"probe_groups":len(results),"assertion_cases":sum(x["cases"] for x in results),"results":results}
  print(json.dumps(out,indent=2))
  pathlib.Path("out").mkdir(exist_ok=True);pathlib.Path("out/reuse-proof.json").write_text(json.dumps(out,indent=2)+"\n")
if __name__=="__main__":main()
