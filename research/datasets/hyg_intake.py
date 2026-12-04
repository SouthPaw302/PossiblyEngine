import csv,io,json,math,hashlib,urllib.request
from pathlib import Path
URL="https://raw.githubusercontent.com/astronexus/HYG-Database/3bf37f4b2d5460e1278286320d1d62fab9b493c1/hyg/CURRENT/hygdata_v41.csv"
with urllib.request.urlopen(URL,timeout=90) as f:raw=f.read(50_000_001)
assert len(raw)<50_000_001
rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
assert 110000<len(rows)<130000
states=[]
for r in rows:
 try:
  d=float(r["dist"]);xyz=[float(r[k]) for k in ("x","y","z")]; mag=float(r["mag"])
 except (ValueError,TypeError,KeyError):continue
 if not all(map(math.isfinite,[d,mag,*xyz])) or not 0<d<100000:continue
 if abs(math.sqrt(sum(v*v for v in xyz))-d)>max(.05,d*.0005):continue
 states.append({"id":r["id"],"name":r["proper"] or "HYG "+r["id"],"xyz_pc":xyz,"distance_pc":d,"magnitude":mag,"spectral_type":r["spect"] or None})
assert len({s["id"] for s in states})==len(states)
near=sorted((s for s in states if s["distance_pc"]<=20),key=lambda s:(s["distance_pc"],s["id"]))
bright=[s for s in near if s["magnitude"]<=6]
assert 100<len(near)<10000 and 0<len(bright)<len(near)
out=Path("out/hyg");out.mkdir(parents=True,exist_ok=True)
state={"schema":"possibly.catalogue.v0","domain":"stellar","frame":"J2000 equatorial heliocentric Cartesian","units":"pc","source":{"url":URL,"sha256":hashlib.sha256(raw).hexdigest(),"attribution":"HYG Database v4.1 by David Nash / Astronomy Nexus","license":"CC BY-SA 4.0","license_url":"https://creativecommons.org/licenses/by-sa/4.0/","modifications":"filtered valid distances, converted fields to JSON, selected <=20 pc; no completeness claim"},"constraints":{"max_distance_pc":20},"stars":near}
(out/"state.json").write_text(json.dumps(state))
(out/"ATTRIBUTION.txt").write_text("HYG Database v4.1 by David Nash / Astronomy Nexus\nSource: "+URL+"\nCC BY-SA 4.0 https://creativecommons.org/licenses/by-sa/4.0/\nDerived JSON: filtered and reformatted. Render: illustrative markers.\n")
print(json.dumps({"source_rows":len(rows),"usable_positions":len(states),"within_20_pc":len(near),"within_20_pc_mag_le_6":len(bright),"source_sha256":state["source"]["sha256"],"nearest":near[0]["name"]}))
