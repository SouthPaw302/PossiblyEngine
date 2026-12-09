import hashlib,json
from pathlib import Path
from PIL import Image
from possibly import Store
out=Path("out/adapter-native")
r=json.loads((out/"interaction.json").read_text())
assert r["status"]=="PASS_NATIVE_NAVIGATOR" and not r["errors"]
captures=[]
for name in ("terrain","contradiction","stellar","unique","hyg"):
    p=out/(name+".png");im=Image.open(p).convert("RGB")
    assert im.size==(1440,900) and len(im.getcolors(im.width*im.height))>100
    captures.append({"name":name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"width":im.width,"height":im.height})
assert len({x["sha256"] for x in captures})==5
with Store(out/"navigator.sqlite",readonly=True) as s:
    audit=s.audit()
    assert audit["kinds"]["state"]>=7
    frames=[s.get(i)["body"]["definition"] for i in s.ids("frame")]
    assert any("J2000" in x for x in frames)
report={"status":"PASS_ADAPTER_NATIVE","captures":captures,"audit":audit,"interaction":r}
(out/"native-result.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print("ADAPTER_NATIVE_RESULT "+json.dumps(report,sort_keys=True),flush=True)
