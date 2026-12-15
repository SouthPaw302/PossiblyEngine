"""Evidence-bound stellar estimates; no invented radii, temperatures or radial velocities."""
import math,csv,io,json,os
from pathlib import Path
from functools import lru_cache
from .contract import check,hash_bytes,canonical,parse
from .scientific_store import GAIA
MAS_RAD=math.pi/(180*3600*1000)
AUYR_KMS=4.740470463533349
DOCUMENTATION="https://gea.esac.esa.int/archive/documentation/GDR3/Gaia_archive/chap_datamodel/sec_dm_main_source_catalogue/ssec_dm_gaia_source.html"

def num(v):
    if v is None or v=="":return None
    x=float(v);check(math.isfinite(x),"nonfinite stellar measurement");return x
def photometry(raw,ids):
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    check({"source_id","phot_bp_mean_mag","phot_rp_mean_mag"}<=set(reader.fieldnames or []),"photometry schema")
    out={}
    for row in reader:
        sid=row["source_id"]
        check(sid in ids and sid not in out,"unexpected or duplicate photometric ID")
        bp=num(row["phot_bp_mean_mag"]);rp=num(row["phot_rp_mean_mag"])
        out[sid]={"bp":bp,"rp":rp,"bp_rp":bp-rp if bp is not None and rp is not None else None}
    check(out,"empty photometric lookup")
    return out
def lookup_query(release,ids):
    check(release in ("DR3","DR4") and 1<=len(ids)<=128 and len(set(ids))==len(ids) and all(isinstance(i,str) and i.isascii() and i.isdigit() and 0<int(i)<12*(1<<59) for i in ids),"invalid photometry scope")
    return "SELECT source_id,phot_bp_mean_mag,phot_rp_mean_mag FROM gaia"+release.lower()+".gaia_source WHERE source_id IN ("+",".join(ids)+")"
@lru_cache(maxsize=4)
def read_photometry(directory,signature,stamps):
    p=Path(directory);m=parse((p/"manifest.json").read_bytes());check(m["schema"]=="possibly.stellar-photometry.v1" and m["catalogue_manifest_sha256"]==signature,"photometry not for this snapshot")
    result={}
    for e in m["releases"]:
        rel=e["release"];raw=(p/(rel.lower()+".csv")).read_bytes()
        check(hash_bytes(raw)==e["raw_sha256"] and e["query"]==lookup_query(rel,e["requested_ids"]) and e["endpoint"]=="https://gea.esac.esa.int/tap-server/tap/sync","photometry evidence mismatch")
        check(rel not in result,"duplicate release")
        result[rel]=(photometry(raw,set(e["requested_ids"])),e)
    return result
def photometry_context(bundle):
    path=os.environ.get("POSSIBLY_STELLAR_PHOTOMETRY")
    if not path:return {}
    p=Path(path).resolve();signature=hash_bytes((Path(bundle)/"manifest.json").read_bytes())
    stamps=tuple((x,(p/x).stat().st_mtime_ns,(p/x).stat().st_size) for x in ("manifest.json","dr3.csv","dr4.csv"))
    return read_photometry(str(p),signature,stamps)
def color_sample(ctx,key,sid):
    m=GAIA.fullmatch(key)
    if not m:return None
    rel="DR"+m.group(1)
    if rel not in ctx:return None
    records,e=ctx[rel]
    if sid not in records:return None
    return {**records[sid],"source_sha256":e["raw_sha256"],"release":rel,"retrieved_utc":e["retrieved_utc"]}
def color_proxy(bp_rp):
    if bp_rp is None:return "#d5dbe3"
    # Explicitly artistic BP-RP palette, not measured RGB, temperature or spectrum.
    stops=[(-.5,(150,185,255)),(.6,(244,246,255)),(1.5,(255,218,165)),(3.5,(255,142,91))]
    v=max(stops[0][0],min(stops[-1][0],bp_rp))
    for (lo,a),(hi,b) in zip(stops,stops[1:]):
        if v<=hi:
            t=(v-lo)/(hi-lo);return "#"+"".join(f"{round(x+(y-x)*t):02x}" for x,y in zip(a,b))
def reconstruct(layer,candidate,years=0,phot=None,*,_verified_digest=None):
    check(type(candidate) is int and 0<=candidate<len(layer["rows"]) and type(years) in (int,float) and math.isfinite(years) and abs(years)<=100,"invalid reconstruction scope")
    r=layer["rows"][candidate];v=r["values"];c=layer["columns"];key=layer["key"];gaia=bool(GAIA.fullmatch(key))
    check(gaia or key in ("hyg","exoplanets") or key.startswith("roman-wfi-sources"),"unsupported stellar record")
    distance=num(v.get("distance")) if c.get("distance")=="pc" else None
    if key.startswith("roman-"):distance=None
    sigma=num(v.get("distance_sigma")) if gaia else None
    xyz=[num(v.get(k)) for k in "xyz"] if all(c.get(k)=="pc" for k in "xyz") else None
    if xyz is not None and any(x is None for x in xyz):xyz=None
    mag=num(v.get("magnitude")) if c.get("magnitude")=="mag" else None
    band="Gaia G" if gaia else "HYG V" if key=="hyg" else "Roman F106 AB" if key.startswith("roman-") else None
    absolute=mag-5*math.log10(distance/10) if mag is not None and distance is not None and distance>0 else None
    abs_sigma=5/math.log(10)*sigma/distance if absolute is not None and sigma is not None else None
    bounds=None
    if gaia:
        p=num(v["parallax"]);e=num(v["parallax_error"])
        check(p>e>0,"invalid parallax interval")
        bounds=[1000/(p+e),1000/(p-e)]
    motion=None;projected=None;epoch=num(v.get("epoch")) if gaia else None
    pmra=num(v.get("pmra")) if gaia else None;pmdec=num(v.get("pmdec")) if gaia else None
    if gaia and pmra is not None and pmdec is not None:
        a,d=map(math.radians,(num(v["ra"]),num(v["dec"])))
        u=[math.cos(d)*math.cos(a),math.cos(d)*math.sin(a),math.sin(d)]
        ea=[-math.sin(a),math.cos(a),0];ed=[-math.cos(a)*math.sin(d),-math.sin(a)*math.sin(d),math.cos(d)]
        w=[MAS_RAD*(pmra*x+pmdec*y) for x,y in zip(ea,ed)]
        mu=math.hypot(pmra,pmdec)
        # Tangential-only rectilinear model, not a complete space-motion ephemeris.
        projected=[distance*(x+years*y) for x,y in zip(u,w)]
        motion=dict(pmra_cosdec_mas_yr=pmra,pmdec_mas_yr=pmdec,total_mas_yr=mu,tangential_speed_km_s=AUYR_KMS*mu*distance/1000,radial_velocity_km_s=None,model="constant tangential velocity; radial component unknown",offset_years=years,projected_epoch=epoch+years,projected_xyz_pc=projected,propagated_covariance=None)
    bp_rp=phot["bp_rp"] if phot else None
    return dict(schema="possibly.stellar-reconstruction.v1",key=key,candidate=candidate,record_id=r["id"],frame=layer["frame"],layer_sha256=_verified_digest or hash_bytes(canonical(layer)),source_sha256=layer["source"]["content_sha256"],
        xyz_pc=xyz,distance_pc=distance,distance_sigma_pc=sigma,parallax_one_sigma_distance_interval_pc=bounds,epoch=epoch,
        apparent_magnitude=mag,photometric_band=band,absolute_magnitude_uncorrected=absolute,absolute_magnitude_distance_sigma_only=abs_sigma,
        bolometric_luminosity_solar=None,temperature_k=None,physical_radius_solar=None,extinction_mag=None,
        photometry=phot,bp_rp=bp_rp,display_color=color_proxy(bp_rp),display_color_basis="illustrative observed BP-RP palette" if bp_rp is not None else "neutral marker; color unknown",
        motion=motion,limitations="Inverse-parallax estimates; interval varies parallax by one reported standard error, not a full confidence interval. Absolute magnitude uncorrected for extinction; no bolometric luminosity inferred. Motion excludes radial velocity, acceleration and covariance; no claim of a physical future ephemeris. Roman angular detections have no depth.")
def parallax_alternatives(layer,info):
    """Finite sensitivity samples, not a posterior or an exhaustive physical solution."""
    if not GAIA.fullmatch(layer["key"]) or info["xyz_pc"] is None:return None
    row=layer["rows"][info["candidate"]]
    p=num(row["values"]["parallax"]);e=num(row["values"]["parallax_error"])
    u=[x/info["distance_pc"] for x in info["xyz_pc"]]
    alternatives=[]
    for z in (-1,-.5,0,.5,1):
        predicted=p+z*e
        d=1000/predicted
        alternatives.append(dict(offset_sigma=z,parallax_mas=predicted,distance_pc=d,xyz_pc=[x*d for x in u],relative_gaussian_likelihood=math.exp(-.5*z*z)))
    return dict(schema="possibly.empirical-parallax-alternatives.v1",origin=layer["origin"],record_id=info["record_id"],layer_sha256=info["layer_sha256"],source_sha256=info["source_sha256"],observed_parallax_mas=p,reported_sigma_mas=e,alternatives=alternatives,limitations="Five sensitivity samples across one reported parallax standard error, fixed sky direction. Relative Gaussian likelihood assumes the reported error model; not posterior probabilities, confidence bounds, or a complete set of physical alternatives. No extinction, covariance or radial velocity inferred.")

def enrich_atlas(bundle,layer,a):
    key=layer["key"]
    if not (GAIA.fullmatch(key) or key in ("hyg","exoplanets") or key.startswith("roman-wfi-sources")):return a
    ctx=photometry_context(bundle);r=layer["rows"][a["selected_index"]]
    info=reconstruct(layer,a["selected_index"],phot=color_sample(ctx,key,r["id"]));a["stellar_reconstruction"]=info
    for p in a["points"]:
        sample=color_sample(ctx,key,p["id"])
        if GAIA.fullmatch(key):p["style"]["color"]=color_proxy(sample["bp_rp"] if sample else None)
    alternatives=parallax_alternatives(layer,info)
    if alternatives is not None:
        a["empirical_inverse"]=alternatives
        chosen=next((x for x in a["points"] if x["selected"]),None)
        if chosen is not None and info["distance_pc"]>0:
            from .stellar_stream import TILE,SCALE
            # Match atlas_geometry's actual Cartesian display transform, including normalized base layers.
            if TILE.fullmatch(key):scale=SCALE
            else:
                import numpy as np
                arr=np.asarray([[num(r["values"][k]) for k in "xyz"] for r in layer["rows"] if all(r["values"].get(k) is not None for k in "xyz")],dtype=float)
                span=float(np.ptp(arr,axis=0).max())
                scale=28/span if span>1e-12 else None
            if scale is not None:
                xyz=info["xyz_pc"];center=chosen["xyz"]
                vertices=[[c+(v-x)*scale for c,v,x in zip(center,s["xyz_pc"],xyz)] for s in alternatives["alternatives"]]
                a["lines"].append(dict(vertices=[vertices[-1],vertices[0]],selected=True,kind="parallax_one_sigma"))
                alternatives["display_vertices"]=vertices
    return a


def reconstruct_many(layer,years=0,photometry_by_id=None):
    """Read-only traversal; one source digest, not one serialization per row."""
    digest=hash_bytes(canonical(layer))
    for i,row in enumerate(layer["rows"]):
        yield reconstruct(layer,i,years,(photometry_by_id or {}).get(row["id"]),_verified_digest=digest)
