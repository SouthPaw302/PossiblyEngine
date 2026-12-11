"""Build independently attributed, bounded real stellar datasets for Godot."""
import csv,io,json,math,hashlib,urllib.request,urllib.parse,datetime,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"universe/data"
HYG="https://raw.githubusercontent.com/astronexus/HYG-Database/3bf37f4b2d5460e1278286320d1d62fab9b493c1/hyg/CURRENT/hygdata_v41.csv"
ESA="https://gea.esac.esa.int/tap-server/tap/sync"
AIP="https://gaia.aip.de/tap/sync"
ARI="https://gaia.ari.uni-heidelberg.de/tap/sync"
def fetch(url,params=None,limit=50_000_000,timeout=75):
    request=urllib.request.Request(url,data=urllib.parse.urlencode(params).encode() if params else None,headers={"User-Agent":"PossiblyEngine scientific visualization/1.0"})
    with urllib.request.urlopen(request,timeout=timeout) as r:raw=r.read(limit+1)
    if len(raw)>limit:raise ValueError("Response too large")
    return raw
def digest(b):return hashlib.sha256(b).hexdigest()
def number(x):
    try:
        v=float(x)
        return v if math.isfinite(v) else None
    except (TypeError,ValueError):return None
def write(name,rows,source):
    source={**source,"count":len(rows),"schema":"possibly.stellar-world.v1","frame":"equatorial Cartesian; x,y,z in parsecs; rendered with x,z,-y mapping","retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
    payload={"source":source,"stars":rows}
    path=OUT/(name+".json")
    path.write_text(json.dumps(payload,separators=(",",":"),allow_nan=False),encoding="utf-8")
    print("STELLAR_DATA",name,len(rows),digest(path.read_bytes()),flush=True)
    return source
def hyg():
    raw=fetch(HYG)
    rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    if not 110000<len(rows)<130000:raise ValueError("Invalid HYG source count")
    result=[]
    for r in rows:
        d=number(r.get("dist")); xyz=[number(r.get(k)) for k in ("x","y","z")];m=number(r.get("mag"))
        if d is None or not 0<d<100000 or m is None or any(x is None for x in xyz):continue
        if abs(math.sqrt(sum(x*x for x in xyz))-d)>max(.05,d*.0005):continue
        result.append([r["id"],r["proper"] or r.get("bayer") or "HYG "+r["id"],*[round(x,7) for x in xyz],round(m,3),number(r.get("ci")),d,r.get("spect") or "",number(r.get("absmag"))])
    if len({x[0] for x in result})!=len(result) or len(result)<100000:raise ValueError("HYG validation failed")
    result.sort(key=lambda x:(x[7],x[0]))
    source={"name":"HYG v4.1","url":HYG,"sha256":digest(raw),"license":"CC BY-SA 4.0","credit":"HYG Database v4.1 by David Nash / Astronomy Nexus","limitations":"Valid source coordinates; no completeness claim. Heliocentric J2000. Display sprite sizes are illustrative.","columns":["id","name","x_pc","y_pc","z_pc","apparent_mag","B-V","distance_pc","spectral_type","absolute_mag"]}
    near=[x for x in result if x[7]<=20]
    if len(near)!=1900:raise ValueError("HYG nearby count changed")
    return [write("hyg-near",near,source),write("hyg-wide",result,source)]
def gaia():
    # No whole-archive mirroring: explicit finite high-SNR nearby sample, preserve measured quantities.
    cols="source_id,ref_epoch,ra,dec,parallax,parallax_error,pmra,pmdec,phot_g_mean_mag,bp_rp"
    queries=[f"SELECT TOP 10000 {cols} FROM gaiadr3.gaia_source WHERE parallax > 50 AND parallax_error > 0 AND parallax_over_error > 10 ORDER BY parallax DESC",
             f"SELECT TOP 256 {cols} FROM gaiadr3.gaia_source WHERE source_id IN (5853498713190525696,4472832130942575872,3864972938605115520,762815470562110464)"]
    for q in queries:
        for url in (AIP,ARI,ESA):
            try:
                raw=fetch(url,{"REQUEST":"doQuery","LANG":"ADQL","FORMAT":"csv","QUERY":q},4_000_000,45)
                rows=list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
                if not 0<len(rows)<=10000:raise ValueError("Invalid Gaia count")
                result=[]
                for r in rows:
                    a,d,p,e=[float(r[k]) for k in ("ra","dec","parallax","parallax_error")]
                    if not (0<=a<=360 and -90<=d<=90 and p>50 and e>0 and p>10*e):raise ValueError("Astrometric guard")
                    ar,dr=map(math.radians,(a,d));dist=1000/p
                    result.append([r["source_id"],"Gaia DR3 "+r["source_id"],dist*math.cos(dr)*math.cos(ar),dist*math.cos(dr)*math.sin(ar),dist*math.sin(dr),number(r.get("phot_g_mean_mag")),number(r.get("bp_rp")),dist,number(r.get("parallax_error")),number(r.get("ref_epoch")),number(r.get("pmra")),number(r.get("pmdec")),p,1000*e/p**2])
                if len({r[0] for r in result})!=len(result):raise ValueError("Duplicate Gaia IDs")
                return write("gaia-dr3",result,{"name":"Gaia DR3","url":url,"query":q,"sha256":digest(raw),"license":"CC BY-NC 3.0 IGO","credit":"ESA mission Gaia; Gaia Data Processing and Analysis Consortium (DPAC)","limitations":"High-SNR bounded sample, ICRS reference epoch; inverse-parallax distances approximate. No zero-point/covariance correction, motion or full census. Noncommercial research.","columns":["id","name","x_pc","y_pc","z_pc","G_mag","BP-RP","distance_pc","parallax_error_mas","epoch","pmra_mas_yr","pmdec_mas_yr","parallax_mas","distance_sigma_pc"]})
            except (OSError,ValueError,KeyError,TypeError) as e:print("Gaia attempt failed",url,type(e).__name__,flush=True)
    return None
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=hyg()
    docs=[]
    for folder in ("docs","research"):
        for path in sorted((ROOT/folder).rglob("*.md")):
            if path.is_file():docs.append({"path":str(path.relative_to(ROOT)),"text":path.read_text(encoding="utf-8",errors="replace")[:40000]})
    (OUT/"research-library.json").write_text(json.dumps(docs,separators=(",",":")),encoding="utf-8")
    print("RESEARCH_LIBRARY",len(docs),flush=True)
    g=gaia() if os.environ.get("POSSIBLY_SKIP_GAIA")!="1" else None
    if g:manifest.append(g)
    else:
        (OUT/"gaia-dr3.json").unlink(missing_ok=True)
        print("GAIA_UNAVAILABLE: no synthetic substitute",flush=True)
    (OUT/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    if os.environ.get("POSSIBLY_REQUIRE_GAIA")=="1" and not g:raise SystemExit("Gaia intake unavailable")
if __name__=="__main__":main()
