"""Fetch a bounded real orthophoto and independently check its georeferenced extent."""
import argparse,base64,hashlib,io,json
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import urlopen,Request
from PIL import Image
from possibly.catalogue import load_layer
from possibly.terrain_surface import terrain_surface
from possibly.terrain_imagery import URL,CREDIT,TERMS,attach
def fetch(url,limit):
    with urlopen(Request(url,headers={"User-Agent":"PossiblyEngine bounded terrain research"}),timeout=45) as r:
        if urlsplit(r.geturl()).scheme!="https" or urlsplit(r.geturl()).hostname!="imagery.nationalmap.gov":raise ValueError("Unexpected imagery host")
        data=r.read(limit+1)
        if len(data)>limit:raise ValueError("Oversized imagery response")
        return data
def main():
    p=argparse.ArgumentParser();p.add_argument("--catalogues",type=Path,required=True);a=p.parse_args()
    surface=terrain_surface(load_layer(a.catalogues,"srtm"))
    bbox=surface["bbox"]
    args={"bbox":",".join(map(str,bbox)),"bboxSR":"4326","imageSR":"4326","size":"512,512","format":"png","adjustAspectRatio":"false","f":"json"}
    meta=json.loads(fetch(URL+"?"+urlencode(args),100000))
    ext=meta["extent"]
    if ext["spatialReference"].get("wkid")!=4326 or any(abs(x-y)>1e-8 for x,y in zip(bbox,[ext[k] for k in ("xmin","ymin","xmax","ymax")])):raise ValueError("Provider imagery extent does not match DEM")
    href=meta["href"]
    if urlsplit(href).scheme!="https" or urlsplit(href).hostname!="imagery.nationalmap.gov":raise ValueError("Unexpected returned image host")
    raw=fetch(href,2_000_000)
    with Image.open(io.BytesIO(raw)) as im:
        if im.size!=(512,512):raise ValueError("Unexpected image size")
        rgb=im.convert("RGB")
        if max(v[1]-v[0] for v in rgb.getextrema())<10:raise ValueError("Blank image")
        stream=io.BytesIO();rgb.save(stream,format="PNG");raw=stream.getvalue()
    r={"schema":"possibly.terrain-ortho.v1","service":URL,"bbox":bbox,"attribution":CREDIT,"terms":TERMS,"retrieved_utc":datetime.now(timezone.utc).isoformat(),"sha256":hashlib.sha256(raw).hexdigest(),"png":base64.b64encode(raw).decode(),"scope":"Orthorectified aerial imagery, not same-date elevation or satellite observation"}
    (a.catalogues/"terrain-ortho.json").write_text(json.dumps(r))
    assert attach(a.catalogues,{"surface":surface})["surface"]["imagery"]["sha256"]==r["sha256"]
    print("PASS_USGS_ORTHO_TEXTURE",r["sha256"])
if __name__=="__main__":main()
