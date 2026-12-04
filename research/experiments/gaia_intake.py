"""Bounded live catalogue intake; never substitute synthetic records for a failed query."""
import csv, io, json, math, hashlib, urllib.request, urllib.parse, datetime
from pathlib import Path
QUERY="SELECT TOP 256 source_id,ref_epoch,ra,dec,parallax,parallax_error,pmra,pmdec FROM gaiadr4.gaia_source WHERE parallax > 50 AND parallax_error > 0 AND parallax > 10 * parallax_error ORDER BY parallax DESC"
ENDPOINT="https://gea.esac.esa.int/tap-server/tap/sync"
def convert(raw):
 rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
 assert 0<len(rows)<=256, "missing or invalid catalogue response"
 stars=[]
 for r in rows:
  a,d,p,e=(float(r[k]) for k in ("ra","dec","parallax","parallax_error"))
  assert all(map(math.isfinite,(a,d,p,e))) and 0<=a<=360 and -90<=d<=90 and p>50 and e>0 and p>10*e
  assert str(r["source_id"]).isdigit()
  dist=1000/p; ar,dr=map(math.radians,(a,d))
  stars.append({"source_id":r["source_id"],"observation":r,"distance_pc_estimate":dist,"distance_pc_sigma_linear":1000*e/(p*p),"xyz_pc":[dist*math.cos(dr)*math.cos(ar),dist*math.cos(dr)*math.sin(ar),dist*math.sin(dr)]})
 assert len({s["source_id"] for s in stars})==len(stars)
 return stars
def main():
 payload=urllib.parse.urlencode({"REQUEST":"doQuery","LANG":"ADQL","FORMAT":"csv","QUERY":QUERY}).encode()
 req=urllib.request.Request(ENDPOINT,data=payload,headers={"User-Agent":"PossiblyEngine-Phase0-research/0.1"})
 with urllib.request.urlopen(req,timeout=90) as response: raw=response.read(2_000_001)
 assert len(raw)<=2_000_000
 stars=convert(raw)
 out=Path("out/gaia");out.mkdir(parents=True,exist_ok=True)
 (out/"catalogue.csv").write_bytes(raw)
 state={"schema":"possibly.gaia.v0","release":"DR4","frame":"ICRS","units":"pc","evidence":{"class":"observed_catalogue","endpoint":ENDPOINT,"query":QUERY,"retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"sha256":hashlib.sha256(raw).hexdigest(),"credit":"ESA/Gaia/DPAC"},"inference":{"class":"approximate_inverse_parallax","limitations":"high-SNR selected sample; no zero-point correction or full covariance; not a complete census"},"stars":stars}
 (out/"state.json").write_text(json.dumps(state,indent=2))
 print(json.dumps({"rows":len(stars),"sha256":state["evidence"]["sha256"],"release":"DR4"}))
if __name__=="__main__": main()
