"""Bounded synthetic state -> native GodRender video manifest and independent QC."""
import hashlib, json, math, subprocess, sys
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(sys.argv[2]).resolve()
PIN = "03e4d790a2cfb14b4e9848ee5f5f948f9498a4eb"
def read(name):
    return json.loads((ROOT/name).read_text())
def write(name, data):
    (ROOT/name).write_text(json.dumps(data, indent=2, sort_keys=True)+"\n")
def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def require(condition, message):
    if not condition:
        raise ValueError(message)
def check_state(s):
    require(s["schema"]=="possibly.state.v0" and s["frame"]=="synthetic-cartesian" and s["units"]=="arbitrary","state contract")
    require(s["evidence"]["class"]=="synthetic_observation" and s["inference"]["class"]=="derived_estimate","evidence labels")
    p=np.asarray(s["evidence"]["centers"]+[s["inference"]["map"]], dtype=float)
    require(p.shape==(5,3) and np.isfinite(p).all(),"bounded point contract")
    require(np.abs(p).max()<=6,"bounded geometry")
    return p[:,[0,2,1]]*np.array([1,1,-1])
def camera_check(s):
    p=check_state(s); cam=read("frames/camera.json")
    require(cam["transform"]=="[x,z,-y]" and cam["fps"]==24 and cam["ortho_vertical_size"]==9,"camera contract")
    target=np.asarray(cam["target"],dtype=float)
    require(np.array_equal(target,[1,1,-1]),"camera target")
    require(len(cam["frames"])==48,"camera count")
    errors=[]
    for i,f in enumerate(cam["frames"]):
        angle=.65+.8*i/47
        pos=target+[12*math.cos(angle),9,12*math.sin(angle)]
        require(f["index"]==i and np.linalg.norm(pos-f["camera"])<1e-4,"camera pose")
        forward=target-pos;forward/=np.linalg.norm(forward)
        right=np.cross(forward,[0,1,0]);right/=np.linalg.norm(right)
        up=np.cross(right,forward)
        expected=np.column_stack((320+(p-pos)@right*40,180-(p-pos)@up*40))
        err=float(np.max(np.abs(expected-np.asarray(f["pixels"]))))
        require(err<.5,"independent projection mismatch")
        errors.append(err)
    return cam,max(errors)

def prepare():
    s=read("possibly_phase0_state.json")
    cam,err=camera_check(s)
    for i in range(48):
        require((ROOT/f"frames/frame_{i:03}.png").is_file(),"missing frame")
    video=ROOT/"source.mkv"
    subprocess.run(["ffmpeg","-v","error","-y","-framerate","24","-i",str(ROOT/"frames/frame_%03d.png"),"-c:v","ffv1","-pix_fmt","bgr0",str(video)],check=True)
    write("manifest.json",{"schema":"godrender.production.v1","fps":24,"width":640,"height":360,"human_visual_approval":False,"shots":[{"id":"possibility","seconds":2,"mode":"video_fx","video":{"path":video.name,"sha256":digest(video)},"fx_ids":[]}]})
    write("lineage.json",{"state_sha256":digest(ROOT/"possibly_phase0_state.json"),"camera_sha256":digest(ROOT/"frames/camera.json"),"manifest_sha256":digest(ROOT/"manifest.json"),"source_sha256":digest(video),"frames_sha256":[digest(ROOT/f"frames/frame_{i:03}.png") for i in range(48)],"godrender_revision":PIN,"frame":s["frame"],"units":s["units"],"evidence_class":s["evidence"]["class"],"inference_class":s["inference"]["class"],"max_projection_error_px":err,"scope":"synthetic research, no production or director approval"})

def verify():
    s=read("possibly_phase0_state.json"); cam,err=camera_check(s)
    lineage=read("lineage.json"); manifest=read("manifest.json")
    receipt=read("shot/possibility.receipt.json")
    media=ROOT/"shot/possibility.mp4"
    require(lineage["state_sha256"]==digest(ROOT/"possibly_phase0_state.json") and lineage["camera_sha256"]==digest(ROOT/"frames/camera.json") and lineage["manifest_sha256"]==digest(ROOT/"manifest.json"),"input lineage")
    require(lineage["source_sha256"]==digest(ROOT/"source.mkv")==manifest["shots"][0]["video"]["sha256"]==receipt["source_sha256"],"video lineage")
    require(receipt["source_main_sha"]==PIN and receipt["video_sha256"]==digest(media),"renderer lineage")
    require(receipt["status"]=="TECHNICAL_RENDER_PASS_VISUAL_REVIEW_PENDING" and receipt["human_approval"] is False and receipt["frames"]==48 and receipt["nonidentical_frames"]>0 and receipt["fx_executed"]==[],"receipt")
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_streams","-show_format","-of","json",str(media)]))
    stream=probe["streams"][0]
    require((stream["width"],stream["height"],stream["avg_frame_rate"],int(stream["nb_read_frames"]))==(640,360,"24/1",48),"output geometry or frame count")
    require(abs(float(probe["format"]["duration"])-2)<.05,"duration")
    cap=cv2.VideoCapture(str(media)); require(cap.isOpened(),"video decoder")
    diffs=[]; center_errors=[]; first=None; motion=0
    for i,f in enumerate(cam["frames"]):
        ok,frame=cap.read();require(ok,"decode frame")
        path=ROOT/f"frames/frame_{i:03}.png";require(digest(path)==lineage["frames_sha256"][i],"frame hash")
        src=cv2.imread(str(path)); require(src is not None and src.shape==frame.shape,"source frame")
        diffs.append(float(np.mean(cv2.absdiff(src,frame))))
        if first is None: first=frame.copy()
        elif np.mean(cv2.absdiff(first,frame))>.25: motion+=1
        b,g,r=cv2.split(frame)
        gold=(r>155)&(g>120)&(b<110)
        ys,xs=np.where(gold); require(len(xs)>20,"derived marker absent")
        center_errors.append(float(np.linalg.norm([xs.mean()-f["pixels"][-1][0],ys.mean()-f["pixels"][-1][1]])))
        # Each synthetic sensor must have blue pixels near its projected point.
        for x,y in f["pixels"][:-1]:
            ix,iy=round(x),round(y)
            patch=frame[max(0,iy-9):iy+10,max(0,ix-9):ix+10]
            require(patch.size>0,"sensor outside image")
            pb,pg,pr=cv2.split(patch)
            require(np.count_nonzero((pb>155)&(pg>90)&(pr<150))>=5,"sensor marker absent")
    require(not cap.read()[0],"extra frames");cap.release()
    require(max(diffs)<8 and max(center_errors)<6 and motion>0,"pixel/camera agreement")
    evidence={"status":"PASS_BOUNDED_SYNTHETIC","dimensions":[640,360],"frames":48,"duration_seconds":float(probe["format"]["duration"]),"fps":24,"max_frame_mean_absolute_difference":max(diffs),"max_derived_marker_error_px":max(center_errors),"max_projection_error_px":err,"moving_frames":motion,"lineage":lineage,"receipt":receipt}
    write("verification.json",evidence)
    print(json.dumps({k:v for k,v in evidence.items() if k not in ("lineage","receipt")},sort_keys=True))

if sys.argv[1]=="prepare": prepare()
elif sys.argv[1]=="verify": verify()
else: raise SystemExit("expected prepare or verify")
