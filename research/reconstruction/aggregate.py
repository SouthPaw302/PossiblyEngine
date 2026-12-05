"""Independent artifact replay; distinguish executed data tests from an access hold."""
import hashlib,json,sys
from pathlib import Path
import numpy as np
from PIL import Image
root=Path(sys.argv[1])
runs={r["source"]:r for p in root.glob("*/result.json") for r in [json.loads(p.read_text())]}
assert set(runs)=={"coco","objaverse","shapenet"}
c,o,s=[runs[k] for k in ("coco","objaverse","shapenet")]
assert c["status"]==o["status"]=="PASS_EXECUTION" and s["status"]=="PASS_ACCESS_POLICY"
assert s["disposition"]=="HOLD_NO_ASSET_ACCESS" and s["downloaded_asset_bytes"]==s["asset_count"]==0 and s["gated"]
assert c["photo_bytes"]==0 and c["sampled_masks"]==len(c["rows"])==12
def load_mask(folder,filename,png_sha,mask_sha):
    p=root/folder/filename
    assert hashlib.sha256(p.read_bytes()).hexdigest()==png_sha
    a=np.asarray(Image.open(p))>0
    assert hashlib.sha256(np.ascontiguousarray(a,dtype=np.uint8).tobytes()).hexdigest()==mask_sha
    return a
for r in c["rows"]:
    a=load_mask("recon-coco",r["mask_file"],r["png_sha256"],r["mask_sha256"])
    assert a.shape==tuple(r["image_shape"]) and a.sum()==r["pixels"]
    assert r["annotation_license"]=="CC-BY-4.0" and not r["photo_downloaded"]
    y,x=np.nonzero(a)
    assert [int(x.min()),int(y.min()),int(x.max()-x.min()+1),int(y.max()-y.min()+1)]==r["raster_bbox_xywh"]
    assert r["synthetic_probe"]["front_iou"]==1 and r["synthetic_probe"]["occupied_voxels"][1]==2*r["synthetic_probe"]["occupied_voxels"][0]
assert o["asset_count"]==len(o["rows"])==2
for r in o["rows"]:
    assert r["object_license"] in ("CC0-1.0","CC-BY-4.0") and r["creator"] and r["source_url"]
    a={k:load_mask("recon-objaverse",v["file"],v["sha256"],v["mask_sha256"]) for k,v in r["outputs"].items()}
    assert np.array_equal(a["front"],a["front-alt"]) and r["front_iou"]==1
    side=float((a["side"]&a["side-alt"]).sum()/(a["side"]|a["side-alt"]).sum())
    assert abs(side-r["side_iou"])<1e-10 and side<.99
report={"status":"PASS_BOUNDED_VISUAL_RECONSTRUCTION_COMPARISON","sources":runs,"annotation_masks_verified":12,"authored_meshes_verified":2,"single_view_ambiguity_cases":14,"second_view_discrimination_cases":2,"shapeNet_disposition":"HOLD_NO_ASSET_ACCESS","policy":"COCO annotation masks are not photos or measured 3D geometry; Objaverse authored meshes are references; synthetic variants are proposals; ShapeNet license/access hold is not a mesh execution pass"}
(root/"comparison.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print("VIS_RECON_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
