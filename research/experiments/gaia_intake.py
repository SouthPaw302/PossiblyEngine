"""Bounded live catalogue intake; never substitute synthetic records for a failed query."""
import csv, io, json, math, hashlib, urllib.request, urllib.parse, datetime
from pathlib import Path
# DR4 source IDs cannot be assumed equal to DR3 IDs. Use a spatial cone for DR4 and exact indexed identifiers for DR3.
import argparse
ENDPOINTS={"esa":"https://gea.esac.esa.int/tap-server/tap/sync","aip":"https://gaia.aip.de/tap/sync","ari":"https://gaia.ari.uni-heidelberg.de/tap/sync"}
COLS="source_id,ref_epoch,ra,dec,parallax,parallax_error,pmra,pmdec"
DR3_IDS="5853498713190525696,4472832130942575872,3864972938605115520,762815470562110464"
def query_for(release):
 if release=="DR3":
  return f"SELECT TOP 16 {COLS} FROM gaiadr3.gaia_source WHERE source_id IN ({DR3_IDS})"
 return f"SELECT TOP 16 {COLS} FROM gaiadr4.gaia_source WHERE 1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',217.392,-62.676,0.15)) AND parallax>50 AND parallax_error>0 AND parallax>10*parallax_error"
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
 parser=argparse.ArgumentParser()
 parser.add_argument("--archive",choices=ENDPOINTS,default="esa")
 parser.add_argument("--release",choices=["DR3","DR4"],default="DR4")
 a=parser.parse_args()
 endpoint=ENDPOINTS[a.archive]; query=query_for(a.release)
 payload=urllib.parse.urlencode({"REQUEST":"doQuery","LANG":"ADQL","FORMAT":"csv","QUERY":query}).encode()
 req=urllib.request.Request(endpoint,data=payload,headers={"User-Agent":"PossiblyEngine-Phase0-research/0.1"})
 with urllib.request.urlopen(req,timeout=90) as response: raw=response.read(2_000_001)
 assert len(raw)<=2_000_000
 stars=convert(raw)
 out=Path("out/gaia")/a.release/a.archive;out.mkdir(parents=True,exist_ok=True)
 (out/"catalogue.csv").write_bytes(raw)
 state={"schema":"possibly.gaia.v0","release":a.release,"frame":"ICRS","units":"pc","evidence":{"class":"observed_catalogue","endpoint":endpoint,"query":query,"retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"sha256":hashlib.sha256(raw).hexdigest(),"credit":"ESA/Gaia/DPAC"},"inference":{"class":"approximate_inverse_parallax","limitations":"high-SNR selected sample; no zero-point correction or full covariance; not a complete census"},"stars":stars}
 (out/"state.json").write_text(json.dumps(state,indent=2))
 print(json.dumps({"rows":len(stars),"sha256":state["evidence"]["sha256"],"release":a.release,"archive":a.archive}))
if __name__=="__main__": main()
