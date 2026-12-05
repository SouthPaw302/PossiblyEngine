"""Step 22: bounded visual dataset intake and exact projection ambiguity probes."""
import argparse,collections,datetime,gzip,hashlib,io,json,math,os,resource,struct,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from huggingface_hub import HfApi,hf_hub_download
HERE=Path(__file__).parent
CFG=json.loads((HERE/"sources.json").read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)
def dump(path,data):Path(path).write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+"\n")
def sha(b):return hashlib.sha256(b).hexdigest()
def file_record(api,c,path):
    files=api.get_paths_info(c["repository"],[path],repo_type="dataset",revision=c["revision"],expand=False)
    return next((x for x in files if x.path==path),None)
def download(api,c,path,cache,cap,expected=None,record=None):
    r=record or file_record(api,c,path);require(r is not None,"missing locked file "+path)
    require(0<r.size<=cap,"file cap")
    digest=getattr(getattr(r,"lfs",None),"sha256",None)
    require(digest and (expected is None or digest==expected),"unverified or mismatched LFS digest")
    t=time.perf_counter()
    p=Path(hf_hub_download(c["repository"],path,repo_type="dataset",revision=c["revision"],cache_dir=cache,token=False))
    b=p.read_bytes();require(len(b)==r.size and sha(b)==digest,"download identity mismatch")
    receipt={"repository":c["repository"],"revision":c["revision"],"path":path,"bytes":len(b),"sha256":digest,"download_ms":(time.perf_counter()-t)*1000,"retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
    return b,receipt
def mask_digest(a):return sha(np.ascontiguousarray(a,dtype=np.uint8).tobytes())
def iou(a,b):
    a=np.asarray(a,dtype=bool);b=np.asarray(b,dtype=bool);u=np.count_nonzero(a|b)
    return float(np.count_nonzero(a&b)/u) if u else 1.
def coco(out,cache):
    from pycocotools import mask as cm
    c=CFG["coco"];api=HfApi(token=False)
    raw,receipt=download(api,c,c["path"],cache,21_000_000,c["sha256"])
    require(len(raw)==c["bytes"],"COCO file size mismatch")
    d=json.loads(raw);images={i["id"]:i for i in d["images"]};cats={i["id"]:i["name"] for i in d["categories"]};lic={i["id"]:i for i in d["licenses"]}
    require(len(images)==5000 and len(cats)==80 and len(d["annotations"])==36781,"unexpected validation split")
    require(len(images)==len(d["images"]) and len({a["id"] for a in d["annotations"]})==len(d["annotations"]),"duplicate IDs")
    for a in d["annotations"]:
        require(a["image_id"] in images and a["category_id"] in cats,"invalid annotation link")
    # Annotation-only sample: no photos fetched, no people or animal targets.
    allowed=("chair","couch","bottle","cup","vase","dining table")
    selected=[]
    for name in allowed:
        subset=sorted((a for a in d["annotations"] if cats[a["category_id"]]==name and not a["iscrowd"] and isinstance(a["segmentation"],list) and a["segmentation"] and a["area"]>=1024),key=lambda a:a["id"])
        require(len(subset)>=2,"insufficient annotation candidates")
        selected.extend(subset[:2])
    rows=[]
    for a in selected:
        im=images[a["image_id"]];h,w=int(im["height"]),int(im["width"]);require(0<h*w<=5_000_000,"oversized raster")
        for poly in a["segmentation"]:require(len(poly)>=6 and len(poly)%2==0 and all(math.isfinite(x) for x in poly),"invalid polygon")
        rle=cm.merge(cm.frPyObjects(a["segmentation"],h,w))
        m=cm.decode(rle).astype(bool);require(m.shape==(h,w) and m.any(),"empty mask")
        count=int(m.sum());require(count==int(cm.area(rle)),"mask area mismatch")
        ys,xs=np.nonzero(m);bbox=[int(xs.min()),int(ys.min()),int(xs.max()-xs.min()+1),int(ys.max()-ys.min()+1)]
        require(np.allclose(bbox,cm.toBbox(rle),atol=1e-8),"bbox replay mismatch")
        encoded=cm.encode(np.asfortranarray(m.astype(np.uint8)));require(np.array_equal(cm.decode(encoded).astype(bool),m),"RLE roundtrip")
        # Same front projection, different synthetic depths. Downsample only for the probe.
        crop=m[ys.min():ys.max()+1,xs.min():xs.max()+1]
        small=np.asarray(Image.fromarray(crop.astype(np.uint8)*255).resize((64,64),Image.Resampling.NEAREST))>0
        require(small.any(),"empty downsampled mask")
        v1=np.repeat(small[:,:,None],8,axis=2);v2=np.repeat(small[:,:,None],16,axis=2)
        require(np.array_equal(v1.any(2),v2.any(2)) and int(v2.sum())==2*int(v1.sum()),"depth ambiguity failure")
        file=str(a["id"])+"-mask.png";Image.fromarray(m.astype(np.uint8)*255).save(out/file)
        require(np.array_equal(np.asarray(Image.open(out/file))>0,m),"PNG mismatch")
        il=lic[im["license"]]
        rows.append({"annotation_id":a["id"],"image_id":im["id"],"category":cats[a["category_id"]],"image_shape":[h,w],"annotation_license":"CC-BY-4.0","photo_license_id":im["license"],"photo_license_name":il["name"],"photo_license_url":il["url"],"photo_downloaded":False,"mask_file":file,"mask_sha256":mask_digest(m),"png_sha256":sha((out/file).read_bytes()),"pixels":count,"raster_bbox_xywh":bbox,"source_bbox_xywh":a["bbox"],"evidence_class":"dataset_annotation_mask","synthetic_probe":{"front_iou":iou(v1.any(2),v2.any(2)),"depths_voxels":[8,16],"occupied_voxels":[int(v1.sum()),int(v2.sum())],"status":"AMBIGUOUS_DEPTH"}})
    return {"source":"coco","status":"PASS_EXECUTION","receipt":receipt,"images_indexed":len(images),"annotations_indexed":len(d["annotations"]),"categories_indexed":len(cats),"sampled_masks":len(rows),"photo_bytes":0,"rows":rows,"license":"COCO Consortium annotations CC-BY-4.0; photos not acquired","scope":"2D annotation masks, synthetic depth ambiguity, not recovered real geometry"}
def glb_json(b):
    require(len(b)>=20,"short GLB");magic,version,length=struct.unpack_from("<4sII",b);require(magic==b"glTF" and version==2 and length==len(b),"invalid GLB header")
    n,typ=struct.unpack_from("<I4s",b,12);require(typ==b"JSON" and 20+n<=len(b),"invalid JSON chunk")
    j=json.loads(b[20:20+n]);require(j.get("asset",{}).get("version")=="2.0","unsupported asset")
    require(not any("uri" in x and not x["uri"].startswith("data:") for k in ("buffers","images") for x in j.get(k,[])),"external resource")
    require(not ({"KHR_draco_mesh_compression","EXT_meshopt_compression","KHR_texture_basisu"}&set(j.get("extensionsRequired",[]))),"unsupported compression")
    return j
def mesh_data(b):
    import trimesh
    glb_json(b)
    s=trimesh.load(io.BytesIO(b),file_type="glb",force="scene",process=False,skip_materials=True)
    vertices=[];faces=[];offset=0
    for node in sorted(s.graph.nodes_geometry):
        matrix,g=s.graph[node];m=s.geometry[g]
        require(isinstance(m,trimesh.Trimesh),"not triangle mesh")
        v=trimesh.transform_points(np.asarray(m.vertices),matrix);f=np.asarray(m.faces,dtype=np.int64)
        require(v.ndim==2 and v.shape[1]==3 and len(v)>0 and np.isfinite(v).all() and f.ndim==2 and f.shape[1]==3 and len(f)>0 and f.min()>=0 and f.max()<len(v),"invalid mesh")
        vertices.append(v);faces.append(f+offset);offset+=len(v)
    require(vertices,"no mesh geometry")
    v=np.concatenate(vertices);f=np.concatenate(faces);require(len(f)<=CFG["objaverse"]["max_face_count"] and len(v)<=100000,"geometry cap")
    extent=np.ptp(v,axis=0);require(np.min(extent)>1e-7 and np.max(extent)<1e8,"degenerate dimensions")
    v=(v-(v.min(0)+v.max(0))/2)/extent.max()
    return v,f,extent
def raster(v,f,axes):
    # Fixed camera/world scale shared by all candidates; no recentering/resizing.
    p=np.rint(v[:,list(axes)]*90+63.5).astype(int)
    im=Image.new("1",(128,128),0);d=ImageDraw.Draw(im)
    for tri in f:d.polygon([tuple(map(int,q)) for q in p[tri]],fill=1)
    a=np.asarray(im,dtype=bool);require(a.any(),"empty projection");return a
def objaverse(out,cache):
    c=CFG["objaverse"];api=HfApi(token=False)
    path="metadata/"+c["shard"]+".json.gz"
    raw,receipt=download(api,c,path,cache,5_000_000,c["metadata_sha256"])
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as z:data=z.read(100_000_001)
    require(len(data)<=100_000_000,"metadata inflated cap");meta=json.loads(data);require(isinstance(meta,dict) and len(meta)>100,"invalid shard")
    candidates=[]
    for uid,m in meta.items():
        if not isinstance(m,dict) or m.get("license") not in c["object_licenses"]:continue
        if len(uid)!=32 or any(x not in "0123456789abcdef" for x in uid):continue
        user=m.get("user") or {};author=(user.get("displayName") or user.get("username")) if isinstance(user,dict) else None
        fc=m.get("faceCount");vc=m.get("vertexCount")
        if not author or not m.get("name") or type(fc)!=int or not 12<=fc<=c["max_face_count"] or type(vc)!=int or vc<8:continue
        # Restrict to ordinary manufactured objects; preserve artist attribution.
        words=set(str(m["name"]).lower().replace("_"," ").replace("-"," ").split())
        if not words.intersection({"chair","table","bottle","cup","vase","stool","bench","pot","mug","box","crate"}):continue
        candidates.append((0 if m["license"]=="cc0" else 1,fc,uid,m,author))
    candidates.sort(key=lambda x:(x[0],x[1],x[2]));candidates=candidates[:c["max_candidates"]]
    require(candidates,"no licensed bounded candidates")
    paths=["glbs/"+c["shard"]+"/"+x[2]+".glb" for x in candidates]
    files={r.path:r for r in api.get_paths_info(c["repository"],paths,repo_type="dataset",revision=c["revision"],expand=False)}
    rows=[];rejected=[]
    for _,_,uid,m,author in candidates:
        if len(rows)==c["requested_meshes"]:break
        path="glbs/"+c["shard"]+"/"+uid+".glb";rec=files.get(path)
        if rec is None or not 0<rec.size<=c["max_mesh_bytes"]:rejected.append({"uid":uid,"reason":"missing or size cap"});continue
        try:
            b,br=download(api,c,path,cache,c["max_mesh_bytes"],record=rec)
            v,f,extent=mesh_data(b)
            alt=v.copy();alt[:,2]*=.5
            front=raster(v,f,(0,1));front_alt=raster(alt,f,(0,1));side=raster(v,f,(0,2));side_alt=raster(alt,f,(0,2))
            require(np.array_equal(front,front_alt),"front projection changed")
            require(iou(side,side_alt)<.99,"second view not discriminating")
        except (ValueError,TypeError,KeyError,IndexError,NotImplementedError) as e:
            rejected.append({"uid":uid,"reason":str(e)[:200]});continue
        outputs={}
        for name,a in (("front",front),("front-alt",front_alt),("side",side),("side-alt",side_alt)):
            fn=uid+"-"+name+".png";Image.fromarray(a.astype(np.uint8)*255).save(out/fn);require(np.array_equal(np.asarray(Image.open(out/fn))>0,a),"PNG replay mismatch")
            outputs[name]={"file":fn,"sha256":sha((out/fn).read_bytes()),"mask_sha256":mask_digest(a)}
        rows.append({"uid":uid,"name":m["name"],"creator":author,"source_url":m.get("viewerUrl") or "https://sketchfab.com/3d-models/"+uid,"object_license":"CC0-1.0" if m["license"]=="cc0" else "CC-BY-4.0","license_raw":m["license"],"license_url":"https://creativecommons.org/publicdomain/zero/1.0/" if m["license"]=="cc0" else "https://creativecommons.org/licenses/by/4.0/","receipt":br,"vertices":len(v),"triangles":len(f),"source_extent":extent.tolist(),"normalized_unit":"unitless; no physical scale assumed","evidence_class":"authored_reference_mesh","synthetic_variant":"halve z about normalized bbox center; not an observation","front_iou":iou(front,front_alt),"side_iou":iou(side,side_alt),"outputs":outputs})
    require(len(rows)==c["requested_meshes"],"insufficient valid meshes: "+json.dumps(rejected))
    return {"source":"objaverse","status":"PASS_EXECUTION","metadata_receipt":receipt,"metadata_records":len(meta),"collection_license":c["collection_license"],"asset_count":len(rows),"eligible_bounded_candidates":len(candidates),"rejected_candidates":rejected,"rows":rows,"scope":"authored meshes, fixed orthographic projections, no recovered hidden geometry or physical truth"}
def shapenet(out):
    c=CFG["shapenet"];api=HfApi(token=False)
    info=api.dataset_info(c["repository"],token=False)
    require(info.id==c["repository"] and info.gated in (True,"manual","auto"),"expected gated source; review policy before access")
    # Only public repository metadata, never request asset bytes or grant.
    return {"source":"shapenet","status":"PASS_ACCESS_POLICY","disposition":c["disposition"],"repository":info.id,"revision":info.sha,"gated":info.gated,"terms_url":c["terms"],"scope":c["scope"],"asset_count":0,"downloaded_asset_bytes":0,"reviewed_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
def main():
    p=argparse.ArgumentParser();p.add_argument("--source",choices=["coco","objaverse","shapenet"],required=True);p.add_argument("--output",required=True);p.add_argument("--cache",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    r=shapenet(out) if a.source=="shapenet" else coco(out,a.cache) if a.source=="coco" else objaverse(out,a.cache)
    r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;dump(out/"result.json",r);print("VIS_RECON_RESULT "+json.dumps(r,sort_keys=True),flush=True)
if __name__=="__main__":main()
