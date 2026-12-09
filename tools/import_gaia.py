"""Reopen bounded Gaia research; use existing TAP intake, verify raw data and export."""
import argparse,csv,io,json,math,sys
from pathlib import Path
from decimal import Decimal
from possibly.catalogue import write_layer,load_layer,packet,search,selection,number,SCHEMA
from possibly.contract import canonical,check,hash_bytes
from possibly import Store
from research.experiments.gaia_intake import convert,query_for,ENDPOINTS,DR3_IDS
from research.experiments.gaia_export import export
from tools.build_catalogues import stamp,row,layer

def import_gaia(directory,out,release,archive):
    path=directory/"state.json"
    s=json.loads(path.read_text())
    raw=(directory/"catalogue.csv").read_bytes()
    check(s["schema"]=="possibly.gaia.v0" and s["release"]==release and s["frame"]=="ICRS" and s["units"]=="pc","Gaia release/frame mismatch")
    e=s["evidence"];check(e["endpoint"]==ENDPOINTS[archive] and e["query"]==query_for(release),"Gaia endpoint/query mismatch")
    check(hash_bytes(raw)==e["sha256"],"raw Gaia digest mismatch")
    stars=convert(raw);check(stars==s["stars"] and 0<len(stars)<=16,"Gaia replay/count mismatch")
    ids=set(DR3_IDS.split(","))
    rows=[]
    for st in stars:
        o=st["observation"];sid=st["source_id"]
        ra,dec,p,sigma,epoch=[float(o[k]) for k in ("ra","dec","parallax","parallax_error","ref_epoch")]
        check(all(math.isfinite(x) for x in (ra,dec,p,sigma,epoch)) and 1900<=epoch<=2100,"Gaia invalid epoch/astrometry")
        if release=="DR3":check(sid in ids,"DR3 ID outside requested sample")
        else:
            c=math.sin(math.radians(dec))*math.sin(math.radians(-62.676))+math.cos(math.radians(dec))*math.cos(math.radians(-62.676))*math.cos(math.radians(ra-217.392))
            check(math.degrees(math.acos(max(-1,min(1,c))))<=.1500001,"DR4 outside cone")
        xyz=st["xyz_pc"];check(abs(math.sqrt(sum(x*x for x in xyz))-1000/p)<1e-9,"distance transform residual")
        check(abs(st["distance_pc_sigma_linear"]-1000*sigma/p**2)<1e-9,"uncertainty transform residual")
        vals={**dict(zip("xyz",xyz)),"ra":o["ra"],"dec":o["dec"],"parallax":o["parallax"],"parallax_error":o["parallax_error"],"distance":st["distance_pc_estimate"],"distance_sigma":st["distance_pc_sigma_linear"],"epoch":o["ref_epoch"],"pmra":o.get("pmra") or None,"pmdec":o.get("pmdec") or None}
        rows.append(row(sid,"Gaia "+release+" "+sid,vals,"ICRS catalogue astrometry; inverse-parallax distance and linearized sigma are approximations; no zero-point/covariance correction or time propagation."))
    key="gaia-"+release.lower()
    source={"locator":e["endpoint"],"revision":release+":"+hash_bytes(e["query"].encode()),"content_sha256":e["sha256"],"retrieved_utc":stamp(e["retrieved_utc"]),"license":"CC-BY-NC-3.0-IGO","terms":"Noncommercial research only; ESA commercial authorization required; https://creativecommons.org/licenses/by-nc/3.0/igo/ ; https://www.cosmos.esa.int/web/gaia/credit-and-acknowledgement","attribution":"ESA mission Gaia, processed by Gaia Data Processing and Analysis Consortium (DPAC); archive "+archive,"artifact_sha256":hash_bytes(path.read_bytes())}
    columns={"x":"pc","y":"pc","z":"pc","ra":"deg","dec":"deg","parallax":"mas","parallax_error":"mas","distance":"pc","distance_sigma":"pc","epoch":"yr","pmra":"mas/yr","pmdec":"mas/yr"}
    d=layer(key,"Gaia "+release+" nearby high-SNR sample","ICRS barycentric astrometry; per-record reference epoch in Julian years; derived Cartesian parsecs",columns,"empirical","derived",source,"Bounded "+release+" archive response; distances are approximate inverse parallax estimates; no complete census, zero-point/covariance correction or physical motion.",rows)
    out.mkdir(parents=True,exist_ok=True)
    entry=write_layer(out,d)
    mp=out/"manifest.json"
    m=json.loads(mp.read_text()) if mp.exists() else {"schema":"possibly.catalogue-manifest.v1","layers":[],"holds":["noncommercial Gaia research only","no publication clearance"]}
    check(not any(x["key"]==key for x in m["layers"]),"duplicate Gaia layer")
    m["layers"].append(entry);mp.write_bytes(canonical(m))
    export(path)
    import xml.etree.ElementTree as ET
    check(len(ET.parse(directory/"gaia_sky.vot").findall(".//{*}TR"))==len(rows),"VOTable replay mismatch")
    return entry,d

def main():
    p=argparse.ArgumentParser();p.add_argument("--release",choices=["DR3","DR4"],required=True);p.add_argument("--archive",choices=ENDPOINTS,required=True);p.add_argument("--output",required=True);a=p.parse_args()
    root=Path("out/gaia")/a.release/a.archive;out=Path(a.output)
    entry,d=import_gaia(root,out,a.release,a.archive)
    evidence=Path("out/gaia-evidence");evidence.mkdir(parents=True,exist_ok=True)
    with Store(evidence/"gaia.sqlite") as store:
        d=load_layer(out,entry["key"]);p=packet(store,d)
        assert len(p["solver"]["candidates"])==len(d["rows"]) and len(p["geometry"]["points"])==len(d["rows"])
        q=search(store,d,[{"column":"parallax","op":"gt","value":"50","unit":"mas"}])
        assert len(q["matches"])==len(d["rows"]) and not q["unknown"]
        sid=selection(store,d,0);audit=store.audit()
    report={"status":"PASS_GAIA_IMPORT","release":a.release,"archive":a.archive,"rows":entry["rows"],"source_sha256":d["source"]["content_sha256"],"layer_sha256":entry["sha256"],"selection_id":sid,"votable_rows":entry["rows"],"database_audit":audit,"missing_values":sum(v is None for r in d["rows"] for v in r["values"].values()),"license":d["source"]["license"],"policy":"noncommercial bounded research only; native Gaia Sky runtime not tested; raw data and rendered Gaia imagery not published"}
    (evidence/"result.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print("GAIA_IMPORT_RESULT "+json.dumps(report,sort_keys=True),flush=True)
if __name__=="__main__":main()
