"""Local, bounded Godot -> pinned GodRender cinematic pipeline; never publishes data."""
from pathlib import Path
import hashlib,json,math,os,subprocess,sys,wave,shutil
import numpy as np
from PIL import Image
from .catalogue import load_layer
from .contract import canonical,hash_bytes,check
from .game_labs import atlas_geometry
from .presentation import ambience
ROOT=Path(__file__).resolve().parents[1]
PIN="03e4d790a2cfb14b4e9848ee5f5f948f9498a4eb"
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,data): Path(p).write_text(json.dumps(data,sort_keys=True,indent=2))
def run(cmd,timeout=180):
    subprocess.run([str(x) for x in cmd],check=True,timeout=timeout,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def snapshot(directory,key,candidate):
    layer=load_layer(directory,key)
    check(type(candidate) is int and 0<=candidate<len(layer["rows"]),"selection outside layer")
    from .terrain_imagery import attach
    from .stellar_reconstruction import enrich_atlas
    a=enrich_atlas(directory,layer,attach(directory,atlas_geometry(layer,candidate)))
    check(a["kind"] in ("cartesian","geographic","angular","plot","intervals") and a["points"] and any(p["selected"] for p in a["points"]),"selected record has no spatial geometry")
    return {"schema":"possibly.atlas-cinema.v1","key":key,"candidate":candidate,"record_id":a["selected"]["id"],"title":a["title"],"origin":a["origin"],"kind":a["kind"],"presentation_profile":a["presentation_profile"],"surface":a.get("surface"),"points":a["points"],"stellar_reconstruction":a.get("stellar_reconstruction"),"empirical_inverse":a.get("empirical_inverse"),"exploration":a.get("exploration"),"lines":a.get("lines",[]),"display_axes":a.get("display_axes",[]),"source":a["source"],"layer_sha256":hash_bytes(canonical(layer)),"limitations":a["limitations"],"frame":layer["frame"],"display":a["interpretation"]}
def score(path,profile="stellar"):
    Path(path).write_bytes(ambience(profile))
def render(scene,out,godot,godrender,*,resolution=(640,360)):
    width,height=resolution
    check((width,height) in ((640,360),(1920,1080)),"unsupported cinema resolution")
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    frames=out/"frames";frames.mkdir()
    godrender=Path(godrender).resolve()
    check(subprocess.check_output(["git","-C",str(godrender),"rev-parse","HEAD"],text=True,timeout=10).strip()==PIN,"GodRender revision mismatch")
    check(not subprocess.check_output(["git","-C",str(godrender),"status","--porcelain","--untracked-files=no"],text=True,timeout=10).strip(),"GodRender tracked changes")
    run([sys.executable,godrender/"tools/verify_consolidation.py"])
    run([sys.executable,godrender/"tools/verify_native_identity.py"])
    write(out/"scene.json",scene)
    capture=out/"capture-project";capture.mkdir()
    shutil.copyfile(ROOT/"research/godot/project.godot",capture/"project.godot")
    shutil.copyfile(ROOT/"research/cinematic/atlas_capture.gd",capture/"atlas_capture.gd")
    presentation=ROOT/"navigator/atlas_presentation.gd"
    if not presentation.is_file(): presentation=ROOT/"research/cinematic/atlas_presentation.gd"
    shutil.copyfile(presentation,capture/"atlas_presentation.gd")
    media=ROOT/"navigator/media"
    if media.is_dir():shutil.copytree(media,capture/"media")
    run([godot,"--path",capture,"--rendering-method","gl_compatibility","--audio-driver","Dummy","--resolution",f"{width}x{height}","--script","res://atlas_capture.gd","--",out/"scene.json",frames,str(width),str(height)])
    cam=json.loads((frames/"camera.json").read_text())
    check(cam["fps"]==24 and cam["transform"]=="[x,z,-y]" and cam["size"]==38 and len(cam["frames"])==96,"camera contract")
    points=np.array([p["xyz"] for p in scene["points"]],dtype=float)[:,[0,2,1]]*[1,1,-1]
    focus=points[next(i for i,p in enumerate(scene["points"]) if p["selected"])]
    maxerr=0
    for i,f in enumerate(cam["frames"]):
        t=i/95;angle=.65+.8*t;target=focus*.35*t
        pos=target+[45*math.cos(angle),32,45*math.sin(angle)]
        check(f["index"]==i and np.linalg.norm(pos-f["camera"])<1e-3 and np.linalg.norm(target-f["target"])<1e-3,"camera pose")
        forward=target-pos;forward/=np.linalg.norm(forward)
        right=np.cross(forward,[0,1,0]);right/=np.linalg.norm(right);up=np.cross(right,forward)
        xy=np.column_stack((width/2+(points-pos)@right*height/38,height/2-(points-pos)@up*height/38))
        err=float(np.max(np.abs(xy-np.asarray(f["pixels"]))))
        check(err<.5,"camera projection");maxerr=max(maxerr,err)
        with Image.open(frames/f"frame_{i:03}.png") as image:
            check(image.size==(width,height),"frame dimensions")
    check(len({digest(p) for p in frames.glob("frame_*.png")})>1,"static source")
    run(["ffmpeg","-v","error","-y","-framerate","24","-i",frames/"frame_%03d.png","-c:v","ffv1","-pix_fmt","bgr0",out/"source.mkv"])
    score(out/"ambience.wav",scene["presentation_profile"])
    manifest={"schema":"godrender.production.v1","fps":24,"width":width,"height":height,"human_visual_approval":False,"audio":{"path":"ambience.wav","sha256":digest(out/"ambience.wav")},"shots":[{"id":"atlas","seconds":4,"mode":"video_fx","video":{"path":"source.mkv","sha256":digest(out/"source.mkv")},"fx_ids":[]}]}
    write(out/"manifest.json",manifest)
    cmd=[sys.executable,godrender/"render/godrender_runtime.py"]
    common=["--manifest",out/"manifest.json","--input-root",out]
    run(cmd+["shot"]+common+["--shot-id","atlas","--out",out/"shards/atlas"])
    run(cmd+["assemble"]+common+["--shards",out/"shards","--out",out/"film"])
    receipt=json.loads((out/"film/render_receipt.json").read_text())
    movie=out/"film/godrender_review.mp4"
    shot=receipt["shards"][0]
    check(receipt["sha256"]==digest(movie) and receipt["audio_sha256"]==manifest["audio"]["sha256"] and shot["source_main_sha"]==PIN and shot["source_sha256"]==manifest["shots"][0]["video"]["sha256"] and shot["frames"]==96 and shot["nonidentical_frames"]>0 and not receipt["human_visual_approval"],"GodRender receipt mismatch")
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(movie)],timeout=30))
    video=next(s for s in probe["streams"] if s["codec_type"]=="video")
    audio=next(s for s in probe["streams"] if s["codec_type"]=="audio")
    check((video["width"],video["height"],video["avg_frame_rate"],int(video["nb_read_frames"]))==(width,height,"24/1",96) and audio["codec_name"]=="aac" and abs(float(probe["format"]["duration"])-4)<.15,"media QC")
    pcm=subprocess.check_output(["ffmpeg","-v","error","-i",str(movie),"-map","0:a:0","-f","s16le","-ac","1","-ar","48000","-"],timeout=30)
    samples=np.frombuffer(pcm,dtype="<i2").astype(float)
    check(len(samples)>=48000*3.8 and 100<np.sqrt(np.mean(samples*samples))<16000,"silent, clipped or incomplete audio")
    # Independently decode the output and verify that the selected gold object remains visible at its projected location.
    # Streaming decode avoids retaining ~600 MB for 1080p output.
    selected=next(i for i,p in enumerate(scene["points"]) if p["selected"])
    proc=subprocess.Popen(["ffmpeg","-v","error","-i",str(movie),"-map","0:v:0","-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
    count=0
    try:
        for i in range(96):
            raw=proc.stdout.read(width*height*3)
            check(len(raw)==width*height*3,"short decoded frame")
            frame=np.frombuffer(raw,dtype=np.uint8).reshape(height,width,3)
            x,y=map(round,cam["frames"][i]["pixels"][selected])
            r=max(10,height//36)
            patch=frame[max(0,y-r):y+r+1,max(0,x-r):x+r+1]
            check(patch.size>0 and np.count_nonzero((patch[:,:,0]>155)&(patch[:,:,1]>120)&(patch[:,:,2]<130))>3,"selected marker not visible")
            count+=1
        check(not proc.stdout.read(1) and proc.wait(timeout=30)==0 and count==96,"decoded frame count")
    finally:
        proc.stdout.close()
        if proc.poll() is None:proc.kill();proc.wait()
    result={"status":"PASS_ATLAS_CINEMA","key":scene["key"],"record_id":scene["record_id"],"layer_sha256":scene["layer_sha256"],"source_sha256":scene["source"]["content_sha256"],"scene_sha256":digest(out/"scene.json"),"camera_sha256":digest(frames/"camera.json"),"movie_sha256":digest(movie),"frames":96,"fps":24,"width":width,"height":height,"presentation_profile":scene["presentation_profile"],"audio":"original artistic ambience, not observational sound","max_projection_error_px":maxerr,"godrender_revision":PIN,"human_visual_approval":False}
    write(out/"verification.json",result)
    return result
