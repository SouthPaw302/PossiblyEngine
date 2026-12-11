"""Reconstruct requested geographic grid, not native raster pixel indices."""
import re
from decimal import Decimal
import numpy as np

def terrain_surface(layer,selected=0):
    if layer.get("key") not in ("srtm","copernicus"):return None
    cells={};pixels={}
    for index,row in enumerate(layer["rows"]):
        match=re.match(r"Raster row (\d+) col (\d+);",row["note"])
        v=row["values"]
        if not match or v.get("lon") is None or v.get("lat") is None:raise ValueError("Incomplete DEM coordinate")
        x,y=Decimal(v["lon"]),Decimal(v["lat"])
        z=None if v.get("height") is None else Decimal(v["height"])
        if not x.is_finite() or not y.is_finite() or (z is not None and not z.is_finite()):raise ValueError("Invalid coordinate")
        pixel=tuple(map(int,match.groups()))
        if pixel in pixels and pixels[pixel]!=z:raise ValueError("Conflicting repeated source pixel")
        pixels[pixel]=z
        if (y,x) in cells:raise ValueError("Duplicate requested coordinate")
        cells[y,x]=(index,z)
    ys=sorted({y for y,x in cells});xs=sorted({x for y,x in cells})
    if len(ys)!=41 or len(xs)!=41 or len(cells)!=1681 or any((y,x) not in cells for y in ys for x in xs):raise ValueError("Expected complete requested 41x41 coordinate grid")
    indices=[cells[y,x][0] for y in ys for x in xs]
    heights=[cells[y,x][1] for y in ys for x in xs]
    valid=[float(z) for z in heights if z is not None]
    if not valid:raise ValueError("No valid elevation samples")
    # Match atlas normalization: only valid height rows determine coordinate bounds.
    a=np.array([[float(x),float(y),float(cells[y,x][1])] for y in ys for x in xs if cells[y,x][1] is not None])
    lo=a.min(axis=0);hi=a.max(axis=0);span=hi-lo
    vertices=[];uv=[]
    for y in ys:
        for x in xs:
            z=cells[y,x][1]
            vertices.append(None if z is None else ((np.array([float(x),float(y),float(z)])-(lo+hi)/2)*np.array([32,32,8])/np.maximum(span,1e-12)).tolist())
            uv.append([float((x-xs[0])/(xs[-1]-xs[0])),float((ys[-1]-y)/(ys[-1]-ys[0]))])
    triangles=[]
    for y in range(40):
        for x in range(40):
            i=y*41+x
            for tri in ((i,i+41,i+1),(i+1,i+41,i+42)):
                if all(vertices[k] is not None for k in tri):triangles.extend(tri)
    return {"width":41,"height":41,"vertices":vertices,"uv":uv,"triangles":triangles,"row_indices":indices,"selected_vertex":indices.index(selected),"source_pixels":len(pixels),"missing_samples":1681-len(valid),"height_min_m":min(valid),"height_max_m":max(valid),"bbox":[float(xs[0]),float(ys[0]),float(xs[-1]),float(ys[-1])],"vertical_datum":layer["frame"],"source_sha256":layer["source"]["content_sha256"],"interpretation":"Requested geographic grid; repeated native pixels retained; missing samples have holes, no invented elevations. Normalized axes, adjacent-cell interpolation only."}
