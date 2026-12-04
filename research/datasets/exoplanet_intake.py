import csv,io,json,math,hashlib,urllib.request,urllib.parse,datetime
from pathlib import Path
ENDPOINT="https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
QUERY="SELECT TOP 128 pl_name,hostname,sy_dist,ra,dec,pl_rade,pl_orbsmax,pl_orbper FROM pscomppars WHERE sy_dist>0 AND sy_dist<=30"
url=ENDPOINT+"?"+urllib.parse.urlencode({"query":QUERY,"format":"csv"})
with urllib.request.urlopen(url,timeout=90) as f: raw=f.read(2_000_001)
assert len(raw)<=2_000_000
rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
assert 0<len(rows)<=128
def number(r,k):
 v=r[k]
 if not v:return None
 x=float(v);assert math.isfinite(x);return x
planets=[]
for r in rows:
 d,a,b=[number(r,k) for k in ("sy_dist","ra","dec")]
 assert 0<d<=30 and 0<=a<=360 and -90<=b<=90
 a,b=map(math.radians,(a,b))
 planets.append({"id":r["pl_name"],"host":r["hostname"],"distance_pc":d,"host_xyz_pc":[d*math.cos(b)*math.cos(a),d*math.cos(b)*math.sin(a),d*math.sin(b)],"radius_earth":number(r,"pl_rade"),"semi_major_axis_au":number(r,"pl_orbsmax"),"period_days":number(r,"pl_orbper")})
assert len({x["id"] for x in planets})==len(planets)
out=Path("out/exoplanets");out.mkdir(parents=True,exist_ok=True)
state={"schema":"possibly.catalogue.v0","domain":"exoplanets","frame":"archive equatorial coordinates","units":"pc","source":{"endpoint":ENDPOINT,"query":QUERY,"sha256":hashlib.sha256(raw).hexdigest(),"retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"attribution":"NASA Exoplanet Archive, operated by Caltech under contract with NASA under the Exoplanet Exploration Program","limitations":"composite published parameters, capped sample; nulls retained; host position not planet position"},"planets":planets}
(out/"state.json").write_text(json.dumps(state))
print(json.dumps({"records":len(planets),"hosts":len({p["host"] for p in planets}),"radius_available":sum(p["radius_earth"] is not None for p in planets),"orbit_available":sum(p["semi_major_axis_au"] is not None for p in planets),"sha256":state["source"]["sha256"]}))
