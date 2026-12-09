"""Convert verified research outputs into versioned, separated local catalogues."""
import json,sys,hashlib
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
from possibly.catalogue import number,write_layer,SCHEMA
from possibly.contract import canonical,check,hash_bytes
ROOT=Path(__file__).resolve().parents[1]
ART={r["key"]:r for r in json.loads((ROOT/"adapters/artifacts.json").read_text())["artifacts"]}
# Existing evidence output was produced Dec 5; for old artifacts without a
# provider retrieval timestamp use the actual artifact creation timestamp.
def load(path):
    return json.loads(path.read_text(),parse_float=Decimal,parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite input")))
def stamp(s):
    return datetime.fromisoformat(s.replace("Z","+00:00")).astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00","Z")
def locate(root,key,name):
    paths=list((root/key).rglob(name));check(len(paths)==1,"missing or duplicate artifact file "+key+"/"+name);return paths[0]
def row(id,label,values,note):
    return {"id":str(id),"label":str(label)[:256],"values":{k:number(v) for k,v in values.items()},"note":note}
def layer(key,title,frame,columns,origin,klass,src,limitations,rows):
    return {"schema":SCHEMA,"key":key,"title":title,"frame":frame,"columns":columns,"origin":origin,"evidence_class":klass,"source":src,"limitations":limitations,"rows":rows}
def src(root,key,locator,revision,raw_hash,license,terms,attribution,ts=None):
    artifact=ART[key]
    if ts is None:
        ts=load(root/(key+"-receipt.json"))["created_at"]
        terms+="; retrieval timestamp represents archived artifact creation, not provider observation time"
    return {"locator":locator,"revision":str(revision),"content_sha256":raw_hash,"retrieved_utc":stamp(ts),"license":license,"terms":terms,"attribution":attribution,"artifact_sha256":artifact["sha256"]}
def build(root,out,nasa):
    entries=[]
    def add(d):entries.append(write_layer(out,d))
    h=load(locate(root,"hyg","state.json"));s=h["source"]
    check(h["schema"]=="possibly.catalogue.v0" and h["domain"]=="stellar" and h["units"]=="pc" and s["license"]=="CC BY-SA 4.0" and len(h["stars"])==1900,"HYG archived scope")
    xyz={"x":"pc","y":"pc","z":"pc","distance":"pc","magnitude":"mag"}
    rows=[row(r["id"],r["name"],{**dict(zip(("x","y","z"),r["xyz_pc"])),"distance":r["distance_pc"],"magnitude":r["magnitude"]},"HYG catalogue estimate; no missing velocity fabricated.") for r in h["stars"]]
    add(layer("hyg","HYG nearby stars",h["frame"],xyz,"empirical","derived",src(root,"hyg",s["url"],"v4.1",s["sha256"],"CC-BY-SA-4.0","Separate adapted data; preserve attribution and share-alike",s["attribution"]),"1900 bounded catalogue records <=20 pc, no completeness or physical time propagation.",rows))
    n=load(nasa);s=n["source"];check(n["domain"]=="exoplanets" and 0<len(n["planets"])<=128,"NASA scope")
    # Original JSON output is a freshly retrieved, bounded composite archive.
    rows=[row(r["id"],r["id"],{**dict(zip(("x","y","z"),r["host_xyz_pc"])),"distance":r["distance_pc"],"orbit_au":r["semi_major_axis_au"],"period":r["period_days"]},"Host "+r["host"]+"; coordinates refer to host, not planet; composite values.") for r in n["planets"]]
    ns={"locator":s["endpoint"],"revision":hash_bytes(s["query"].encode()),"content_sha256":s["sha256"],"retrieved_utc":stamp(s["retrieved_utc"]),"license":"NASA-archive-source-terms","terms":"Research intake; acknowledge archive and underlying literature; no redistribution approval.","attribution":s["attribution"],"artifact_sha256":hash_bytes(nasa.read_bytes())}
    add(layer("exoplanets","NASA exoplanet hosts",n["frame"],{"x":"pc","y":"pc","z":"pc","distance":"pc","orbit_au":"AU","period":"day"},"empirical","derived",ns,s["limitations"],rows))
    for k in ("srtm","copernicus"):
        d=load(locate(root,k,"result.json"));rs=load(locate(root,k,"samples.json"));s=d["download"];p=d["provenance"]
        check(d["status"]=="PASS_EXECUTION" and len(rs)==1681 and p["horizontal"]=="EPSG:4326" and "EGM" in p["vertical"],"DEM scope")
        rows=[row(i,"Sample "+str(i),{"lon":r["lon"],"lat":r["lat"],"height":r["height_m"]},"Raster row "+str(r["row"])+" col "+str(r["col"])+"; "+p["vertical"]) for i,r in enumerate(rs)]
        add(layer(k,p["name"],p["horizontal"]+" / "+p["vertical"],{"lon":"deg","lat":"deg","height":"m"},"empirical","derived",src(root,k,p["url"],s["sha256"],s["sha256"],"SRTM-product-terms" if k=="srtm" else "Copernicus-GLO30-product-terms",p["terms_url"]+"; "+p["disposition"],p["citation"],s["retrieved_utc"]),"Separate vertical datum; no fusion or survey accuracy.",rows))
    d=load(locate(root,"osm","result.json"));s=d["download"];p=d["provenance"];m=d["metrics"]
    rows=[row("summary","Bounded OSM extract",{"nodes":m["nodes"],"ways":m["ways"],"relations":m["relations"],"highways":m["complete_highway_ways"],"length":m["sum_complete_way_lengths_m"]},m["length_scope"])]
    add(layer("osm","OSM extract summary","EPSG:4326; source extract summary, no geometry retained",{"nodes":"count","ways":"count","relations":"count","highways":"count","length":"m"},"empirical","derived",src(root,"osm",p["url"],s["sha256"],s["sha256"],"ODbL-1.0",p["terms_url"]+"; separate database",p["citation"],s["retrieved_utc"]),"Summary metrics only; no road graph or routing.",rows))
    for k in ("pdb-small","pdb-large","pubchem"):
        d=load(locate(root,k,"result.json"));check(d["status"]=="PASS_EXECUTION","molecular scope")
        for r in d["records"]:
            identifier=str(r["id"]);a=load(locate(root,k,identifier+"-coordinates.json"));s=r["receipt"]
            check(a["source_sha256"]==s["sha256"] and len(a["atoms"])==r["atom_count"] and a["units"]=="angstrom","coordinate receipt mismatch")
            computed=k=="pubchem"
            for offset in range(0,len(a["atoms"]),4096):
                key=("pubchem-" if computed else "pdb-")+identifier.lower()+("-"+str(offset//4096+1) if len(a["atoms"])>4096 else "")
                rows=[row(i,str(v["element"])+" "+str(i),dict(zip(("x","y","z"),v["xyz_A"])),"Atom-site row; element "+v["element"]+"; "+a["evidence_class"]+("; alternate "+str(v["alternate"]) if "alternate" in v else "")) for i,v in enumerate(a["atoms"][offset:offset+4096],offset)]
                add(layer(key,r["name"]+" ("+identifier+")"+(" part "+str(offset//4096+1) if len(a["atoms"])>4096 else ""),a["frame"],{"x":"angstrom","y":"angstrom","z":"angstrom"},"computed" if computed else "empirical","proposal" if computed else "derived",src(root,k,s["url"],s["sha256"],s["sha256"],"PubChem-source-terms" if computed else "CC0-1.0","Source-specific contributor terms; no redistribution approval." if computed else "wwPDB archive CC0; credit authors",r["source"]+" "+identifier,s["retrieved_utc"]),"Computed conformer, not measured geometry; bonds not displayed." if computed else "Deposited model atom-site rows, not direct independent observations; no folding claim.",rows))
    for k in ("cetacea","trilobita"):
        d=load(locate(root,k,"result.json"));rs=load(locate(root,k,"records.json"));s=d["receipt"]
        check(d["status"]=="PASS_EXECUTION" and len(rs)==100 and d["live_license"]["classification"]=="CC0-1.0","PBDB scope/license")
        rows=[]
        for r in rs:
            check(r["license"]=="CC0-1.0" and 0<=r["min_ma"]<=r["max_ma"],"PBDB age/license")
            rows.append(row(r["id"],r["accepted_name"],{"min_age":r["min_ma"],"max_age":r["max_ma"]},"Published fossil occurrence interval; reference "+str(r["reference_id"])))
        add(layer("pbdb-"+k,"PBDB "+k,"Geological ages in Ma; not spatial coordinates",{"min_age":"Ma","max_age":"Ma"},"empirical","derived",src(root,k,s["url"],s["sha256"],s["sha256"],"CC0-1.0","Archived live CC0 declaration","Paleobiology Database",s["retrieved_utc"]),"Age bounds, not species lifetimes, phylogeny or absence.",rows))
    d=load(locate(root,"gbif","result.json"));rs=load(locate(root,"gbif","records.json"));ds=d["datasets"][0]
    check(d["status"]=="PASS_EXECUTION" and len(rs)==14 and len(d["datasets"])==1 and ds["license"]=="CC0-1.0","GBIF scope")
    rows=[]
    for r in rs:
        check(r["license"]=="CC0-1.0" and r["dataset_license"]=="CC0-1.0" and r["dataset_key"]==ds["key"] and r["occurrence_status"]=="DETECTED","GBIF policy")
        rows.append(row(r["id"],r["species"],{"year":r["year"],"uncertainty":r["coordinate_uncertainty_m"]},"Detected museum occurrence; coarse cell "+str(r["present_day_cell_1deg"])+"; no exact coordinate stored."))
    add(layer("gbif","GBIF museum bird occurrences","Calendar year and reported coordinate uncertainty; no exact location",{"year":"yr","uncertainty":"m"},"empirical","derived",src(root,"gbif","https://doi.org/"+ds["doi"],ds["key"],hash_bytes(locate(root,"gbif","records.json").read_bytes()),"CC0-1.0","Archived normalized records hash; occurrence and dataset licenses matched",ds["citation"]),"Occurrences only, no abundance/absence or exact location.",rows))
    d=load(locate(root,"coco","result.json"));s=d["receipt"];check(d["status"]=="PASS_EXECUTION" and d["photo_bytes"]==0 and len(d["rows"])==12,"COCO scope")
    rows=[]
    for r in d["rows"]:
        check(not r["photo_downloaded"] and r["annotation_license"]=="CC-BY-4.0","COCO policy")
        mask=locate(root,"coco",r["mask_file"]);check(hash_bytes(mask.read_bytes())==r["png_sha256"],"mask hash")
        rows.append(row(r["annotation_id"],r["category"],{"pixels":r["pixels"],"width":r["raster_bbox_xywh"][2],"height":r["raster_bbox_xywh"][3]},"Annotation mask only; photo not fetched; source photo license "+r["photo_license_name"]))
    add(layer("coco","COCO annotation masks","Raster pixel frame; annotation geometry only",{"pixels":"count","width":"pixel","height":"pixel"},"authored","derived",src(root,"coco",s["repository"]+"/"+s["path"],s["revision"],s["sha256"],"CC-BY-4.0","Annotations only; separate photo terms","COCO Consortium / Lin et al.",s["retrieved_utc"]),"12 mask metrics, not photos or measured depth.",rows))
    d=load(locate(root,"objaverse","result.json"));check(d["status"]=="PASS_EXECUTION" and len(d["rows"])==2,"mesh scope")
    for r in d["rows"]:
        check(r["object_license"] in ("CC0-1.0","CC-BY-4.0"),"mesh license hold")
        for v in r["outputs"].values():check(hash_bytes(locate(root,"objaverse",v["file"]).read_bytes())==v["sha256"],"silhouette hash")
        s=r["receipt"]
        # Each object has its own rights and provenance; no shared blanket licence.
        add(layer("mesh-"+r["uid"][:12],r["name"]+" reference mesh","Normalized unitless geometry; no metric scale",{"vertices":"count","triangles":"count","front_iou":"1","side_iou":"1"},"authored","derived",src(root,"objaverse",s["repository"]+"/"+s["path"],s["revision"],s["sha256"],r["object_license"],r["license_url"],r["creator"],s["retrieved_utc"]),"Authored box-like reference and synthetic side-view comparison; no raw mesh republished.",[row(r["uid"],r["name"],{"vertices":r["vertices"],"triangles":r["triangles"],"front_iou":r["front_iou"],"side_iou":r["side_iou"]},r["synthetic_variant"])]))
    import numpy as np
    from research.worlds.world import field,digest
    d=load(locate(root,"terrain","result.json"))
    rows=[]
    for r in d["rows"]:
        h=np.load(locate(root,"terrain",f'height-{r["seed"]}-{r["size"]}.npy'),allow_pickle=False)
        check(digest(h)==r["height_sha256"] and np.array_equal(h,field(r["seed"],r["size"])),"world replay mismatch")
        rows.append(row(f'{r["seed"]}-{r["size"]}',f'Seed {r["seed"]}, {r["size"]} grid',{"seed":r["seed"],"size":r["size"],"min_height":r["min"],"max_height":r["max"]},"Deterministic synthetic terrain, no empirical observation."))
    add(layer("worlds","Procedural terrain archive","Synthetic integer Z-up terrain; arbitrary units",{"seed":"1","size":"count","min_height":"arbitrary","max_height":"arbitrary"},"synthetic","derived",src(root,"terrain","possiblyengine:research/worlds/world.py","possibly.procedural-grid.v1",hash_bytes(locate(root,"terrain","result.json").read_bytes()),"owner-authored-research","Research-only, generator replayed","PossiblyEngine"),"12 bounded worlds; existing interactive terrain remains separate.",rows))
    (out/"manifest.json").write_bytes(canonical({"schema":"possibly.catalogue-manifest.v1","layers":entries,"holds":["Gaia deferred","ShapeNet gated","no publication clearance"]}))
    return entries
if __name__=="__main__":
    root,out,nasa=map(Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
    entries=build(root,out,nasa);print("ADAPTER_IMPORT "+json.dumps(entries),flush=True)
