"""Step 20: bounded acquisition of experimental structure models and computed conformers."""
import argparse,collections,datetime,hashlib,json,math,resource,time,urllib.request,urllib.error
from pathlib import Path
import numpy as np
HERE=Path(__file__).parent
CFG=json.loads((HERE/"sources.json").read_text())
def require(c,m):
    if not c:raise ValueError(m)
def dump(p,d):Path(p).write_text(json.dumps(d,indent=2,sort_keys=True,allow_nan=False)+"\n")
def fetch(url,path,limit=12_000_000):
    t=time.perf_counter()
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"PossiblyEngine/1.0 bounded scientific research (https://github.com/SouthPaw302/PossiblyEngine)"})
            with urllib.request.urlopen(req,timeout=60) as r:
                data=r.read(limit+1);require(0<len(data)<=limit,"response size cap")
                receipt={"url":url,"final_url":r.geturl(),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"content_type":r.headers.get("Content-Type"),"etag":r.headers.get("ETag"),"last_modified":r.headers.get("Last-Modified"),"download_ms":(time.perf_counter()-t)*1000}
            path.write_bytes(data);return receipt
        except urllib.error.HTTPError as e:
            if e.code not in (429,500,502,503,504) or attempt==2:raise
        except (TimeoutError,urllib.error.URLError):
            if attempt==2:raise
        time.sleep(2**(attempt+1))
def summary(x):
    x=np.asarray(x,dtype=np.float64)
    require(x.ndim==2 and x.shape[1]==3 and len(x)>=5 and np.isfinite(x).all(),"invalid coordinates")
    center=x.mean(axis=0)
    return {"atom_count":len(x),"centroid_A":center.tolist(),"bbox_extent_A":np.ptp(x,axis=0).tolist(),"radius_of_gyration_unweighted_A":float(np.sqrt(np.mean(np.sum((x-center)**2,axis=1))))}
def geometry_probe(x):
    """Distances derived from a stored coordinate model, not new measurements."""
    x=np.asarray(x,dtype=np.float64)
    # Maximize separation and conditioning without choosing by desired solution.
    a=x[0];b=x[np.argmax(np.linalg.norm(x-a,axis=1))]
    u=(b-a)/np.linalg.norm(b-a);v=x-a;v=v-(v@u)[:,None]*u
    c=x[np.argmax(np.linalg.norm(v,axis=1))]
    normal=np.cross(b-a,c-a);normal/=np.linalg.norm(normal)
    signed=(x-a)@normal
    d=x[np.argmax(np.abs(signed))]
    require(abs((d-a)@normal)>1e-3,"coplanar molecule")
    # Choose target off plane distinct from fourth anchor, using index and geometry.
    candidates=np.flatnonzero((np.abs(signed)>1e-3)&(np.linalg.norm(x-d,axis=1)>1e-6))
    require(len(candidates)>0,"no independent off-plane target")
    target=x[candidates[np.argmax(np.abs(signed[candidates]))]]
    anchors=np.stack([a,b,c,d]);r=np.linalg.norm(anchors-target,axis=1)
    # Trilaterate analytically with first three anchor ranges; sign undetermined.
    e1=u;v2=c-a-np.dot(c-a,e1)*e1;e2=v2/np.linalg.norm(v2);e3=np.cross(e1,e2)
    L=np.linalg.norm(b-a);i=np.dot(c-a,e1);j=np.dot(c-a,e2)
    X=(r[0]**2-r[1]**2+L**2)/(2*L)
    Y=(r[0]**2-r[2]**2+i*i+j*j-2*i*X)/(2*j)
    h2=r[0]**2-X*X-Y*Y;require(h2>1e-8,"degenerate mirror")
    q=np.stack([a+X*e1+Y*e2+math.sqrt(h2)*e3,a+X*e1+Y*e2-math.sqrt(h2)*e3])
    err=np.max(np.abs(np.linalg.norm(q[:,None,:]-anchors[None,:],axis=2)[:,:3]-r[:3]),axis=1)
    require(np.max(err)<1e-7,"three-distance reconstruction mismatch")
    res=np.abs(np.linalg.norm(q-d,axis=1)-r[3]);valid=np.flatnonzero(res<1e-7)
    require(len(valid)==1,"fourth anchor did not resolve mirror")
    target_error=float(np.linalg.norm(q[valid[0]]-target))
    require(target_error<1e-7,"target reconstruction mismatch")
    # Contradictory fourth range above both feasible values.
    bad=float(np.linalg.norm(q-d,axis=1).max()+1)
    require(not np.any(np.abs(np.linalg.norm(q-d,axis=1)-bad)<1e-7),"contradiction admitted")
    return {"evidence_class":"derived_synthetic_constraints_from_source_coordinates","three_anchor_candidates":2,"four_anchor_candidates":1,"contradictory_candidates":0,"max_three_anchor_residual_A":float(err.max()),"target_reconstruction_error_A":target_error,"mirror_fourth_range_residual_A":float(res[1-valid[0]]),"scope":"single point with exact ranges in stored coordinate frame, not molecular folding or experimental validation"}
def pdb(rec,out,cache):
    from Bio.PDB import MMCIFParser
    from Bio.PDB.MMCIF2Dict import MMCIF2Dict
    path=cache/(rec["id"]+".cif");receipt=fetch(rec["url"],path)
    t=time.perf_counter();d=MMCIF2Dict(str(path))
    require(d["_entry.id"][0].upper()==rec["id"],"entry id mismatch")
    method=d["_exptl.method"];require("X-RAY DIFFRACTION" in method,"unexpected experimental method")
    coord=np.array([d["_atom_site.Cartn_"+k] for k in "xyz"],dtype=float).T
    ids=d["_atom_site.id"];elements=d["_atom_site.type_symbol"];models=d["_atom_site.pdbx_PDB_model_num"]
    require(len(ids)==len(coord)==len(elements)==len(models) and len(set(ids))==len(ids),"atom table identity")
    require(set(models)=={"1"},"unexpected multiple models")
    occup=np.array(d["_atom_site.occupancy"],dtype=float)
    require(np.isfinite(occup).all() and np.all((occup>=0)&(occup<=1.00001)),"occupancy outside range")
    # Independent structured parser; alternate sites retained in raw table, parser may select one.
    structure=MMCIFParser(QUIET=True).get_structure(rec["id"],str(path))
    by_serial={str(a.serial_number):np.asarray(a.coord,dtype=float) for a in structure.get_atoms()}
    common=[i for i,k in enumerate(ids) if k in by_serial]
    require(len(common)>=.8*len(ids),"insufficient parser overlap")
    checks=common[::max(1,len(common)//40)]
    err=max(float(np.max(np.abs(by_serial[ids[i]]-coord[i]))) for i in checks)
    require(err<2e-5,"coordinate parser mismatch")
    # Distinguish atom rows, residues, altlocs, and chain labels.
    chains=d["_atom_site.label_asym_id"];auth=d["_atom_site.auth_asym_id"];alt=d["_atom_site.label_alt_id"]
    kinds=d["_atom_site.group_PDB"]
    rev=d.get("_pdbx_audit_revision_history.revision_date",[])
    resolution=float(d["_refine.ls_d_res_high"][0]);require(0<resolution<10,"invalid reported resolution")
    # Use polymer heavy atoms for reconstruction probe, not solvent/alternate collisions.
    subset=coord[np.array([(g=="ATOM" and e.upper()!="H" and a in (".","?","A")) for g,e,a in zip(kinds,elements,alt)])]
    geom=geometry_probe(subset)
    records=[{"atom_site_id":i,"element":e,"label_asym_id":ch,"auth_asym_id":au,"alternate":al,"occupancy":float(o),"group":g,"xyz_A":xyz.tolist()} for i,e,ch,au,al,o,g,xyz in zip(ids,elements,chains,auth,alt,occup,kinds,coord)]
    dump(out/(rec["id"]+"-coordinates.json"),{"id":rec["id"],"frame":"deposited Cartesian coordinate frame","units":"angstrom","evidence_class":"experimentally_constrained_deposited_model","source_sha256":receipt["sha256"],"atoms":records})
    return {"id":rec["id"],"name":rec["name"],"source":"wwPDB/RCSB","receipt":receipt,"evidence_class":"experimentally_constrained_deposited_model","method":method,"reported_resolution_A":resolution,"latest_revision_date":rev[-1] if rev else None,"citation_title":d.get("_citation.title",[None])[0],"citation_doi":d.get("_citation.pdbx_database_id_DOI",[None])[0],"label_chains":len(set(chains)),"auth_chains":len(set(auth)),"elements":dict(collections.Counter(elements)),"altloc_rows":sum(a not in (".","?") for a in alt),"polymer_atom_rows":sum(g=="ATOM" for g in kinds),"hetero_atom_rows":sum(g=="HETATM" for g in kinds),"independent_parser_checks":len(checks),"max_parser_difference_A":err,**summary(coord),"constraint_probe":geom,"parse_ms":(time.perf_counter()-t)*1000}
def formula(elements):
    c=collections.Counter(elements);keys=(["C","H"]+[k for k in sorted(c) if k not in ("C","H")]) if "C" in c else sorted(c)
    return "".join(k+(str(c[k]) if c[k]>1 else "") for k in keys if c[k])
def pubchem(rec,out,cache):
    # V2000 SDF coordinates and connectivity; identity independently retrieved
    # from property endpoint and verified against explicit atom composition.
    cid=rec["id"];base=f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{cid}"
    path=cache/(str(cid)+".sdf")
    receipt=fetch(base+"/SDF?record_type=3d",path,2_000_000);time.sleep(.45)
    prop=cache/(str(cid)+".json")
    pr=fetch(base+"/property/MolecularFormula,InChIKey,MolecularWeight/JSON",prop,2_000_000);time.sleep(.45)
    t=time.perf_counter();p=json.loads(prop.read_text())["PropertyTable"]["Properties"][0]
    require(int(p["CID"])==cid and p["MolecularFormula"]==rec["formula"],"identity property mismatch")
    lines=path.read_text().splitlines()
    require(len(lines)>5 and "V2000" in lines[3],"unsupported SDF")
    require(lines[0].strip()==str(cid),"SDF title CID mismatch")
    na=int(lines[3][:3]);nb=int(lines[3][3:6]);require(5<=na<=100 and 1<=nb<=150,"unexpected graph size")
    atoms=lines[4:4+na];bonds=lines[4+na:4+na+nb]
    require(len(atoms)==na and len(bonds)==nb,"truncated SDF")
    coord=np.array([[float(l[i:i+10]) for i in (0,10,20)] for l in atoms]);elements=[l[31:34].strip() for l in atoms]
    require(formula(elements)==rec["formula"],"explicit atom formula differs from property")
    edges=[];seen=set();adj={i:set() for i in range(na)}
    for l in bonds:
        a,b,order=int(l[:3])-1,int(l[3:6])-1,int(l[6:9])
        require(0<=a<na and 0<=b<na and a!=b and order in (1,2,3,4),"invalid bond")
        key=tuple(sorted((a,b)));require(key not in seen,"duplicate bond");seen.add(key)
        adj[a].add(b);adj[b].add(a);edges.append({"a":a,"b":b,"order":order,"length_A":float(np.linalg.norm(coord[a]-coord[b]))})
    visited={0};queue=[0]
    while queue:
        for n in adj[queue.pop()]:
            if n not in visited:visited.add(n);queue.append(n)
    require(len(visited)==na,"disconnected conformer")
    require(all(.5<e["length_A"]<3.0 for e in edges),"implausible bond geometry")
    # Independent text replay of each coordinate and graph edge (token parser).
    replay=np.array([[float(v) for v in l.split()[:3]] for l in atoms])
    require(np.array_equal(replay,coord),"SDF parser disagreement")
    require(all([int(v) for v in l.split()[:3]]==[e["a"]+1,e["b"]+1,e["order"]] for l,e in zip(bonds,edges)),"SDF bond replay mismatch")
    geom=geometry_probe(coord)
    dump(out/(str(cid)+"-coordinates.json"),{"cid":cid,"frame":"PubChem computed conformer Cartesian frame","units":"angstrom","evidence_class":"computational_conformer_proposal","source_sha256":receipt["sha256"],"atoms":[{"index":i,"element":e,"xyz_A":v.tolist()} for i,(e,v) in enumerate(zip(elements,coord))],"bonds":edges})
    return {"id":cid,"name":rec["name"],"source":"NIH NCBI PubChem","receipt":receipt,"property_receipt":pr,"evidence_class":"computational_conformer_proposal","formula":formula(elements),"inchi_key":p["InChIKey"],"molecular_weight_g_mol":float(p["MolecularWeight"]),"elements":dict(collections.Counter(elements)),"bonds":nb,"connected_components":1,"min_bond_A":min(e["length_A"] for e in edges),"max_bond_A":max(e["length_A"] for e in edges),"independent_atom_checks":na,"independent_bond_checks":nb,**summary(coord),"constraint_probe":geom,"parse_ms":(time.perf_counter()-t)*1000}
def main():
    p=argparse.ArgumentParser();p.add_argument("--source",choices=["pdb-small","pdb-large","pubchem"],required=True);p.add_argument("--output",required=True);p.add_argument("--cache",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True);cache=Path(a.cache);cache.mkdir(parents=True,exist_ok=True)
    rows=CFG["pubchem"] if a.source=="pubchem" else CFG["pdb"][:2] if a.source=="pdb-small" else CFG["pdb"][2:]
    results=[]
    for rec in rows:
        r=pubchem(rec,out,cache) if a.source=="pubchem" else pdb(rec,out,cache)
        results.append(r);print("MOLECULAR_RECORD "+json.dumps(r,sort_keys=True),flush=True)
    d={"status":"PASS_EXECUTION","source":a.source,"records":results,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"units":"angstrom"}
    dump(out/"result.json",d);print("MOLECULAR_RESULT "+json.dumps(d,sort_keys=True),flush=True)
if __name__=="__main__":main()
