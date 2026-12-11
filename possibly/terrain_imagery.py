"""Optional independently georeferenced USGS orthophoto, not DEM evidence."""
import base64,hashlib,io,json
from pathlib import Path
from PIL import Image
URL="https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer/exportImage"
CREDIT="USGS The National Map / USDA National Agriculture Imagery Program (NAIP)"
TERMS="https://www.usgs.gov/faqs/are-there-any-costs-or-restrictions-usage-data-downloaded-national-map"
def attach(directory,atlas):
    surface=atlas.get("surface")
    if not surface:return atlas
    path=Path(directory)/"terrain-ortho.json"
    if not path.is_file():return atlas
    try:
        if path.stat().st_size>3_000_000:raise ValueError("oversized ortho receipt")
        r=json.loads(path.read_text())
        if r["schema"]!="possibly.terrain-ortho.v1" or r["service"]!=URL or r["attribution"]!=CREDIT or r["terms"]!=TERMS or len(r["bbox"])!=4 or any(abs(a-b)>1e-8 for a,b in zip(surface["bbox"],r["bbox"])):raise ValueError("ortho extent or provenance mismatch")
        image=base64.b64decode(r["png"],validate=True)
        if hashlib.sha256(image).hexdigest()!=r["sha256"]:raise ValueError("ortho digest mismatch")
        with Image.open(io.BytesIO(image)) as im:
            if im.format!="PNG" or im.size!=(512,512):raise ValueError("ortho image contract")
            im.verify()
        surface["imagery"]=r
    except (ValueError,KeyError,TypeError,OSError):
        surface["imagery_status"]="Local imagery rejected; using illustrative material"
    return atlas
