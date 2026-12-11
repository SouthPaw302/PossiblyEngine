"""Reconstruct the bounded DEM raster from the original archived samples."""
import re
import numpy as np

def terrain_surface(layer,selected=0):
    if layer.get("key") not in ("srtm","copernicus"):return None
    rows=layer["rows"]
    cells={}
    for index,row in enumerate(rows):
        match=re.match(r"Raster row (\d+) col (\d+);",row["note"])
        if not match or any(row["values"].get(k) is None for k in ("lon","lat","height")):
            raise ValueError("Incomplete DEM cell")
        cell=tuple(map(int,match.groups()))
        if cell in cells:raise ValueError("Duplicate DEM cell")
        cells[cell]=(index,[float(row["values"][k]) for k in ("lon","lat","height")])
    ys=sorted({y for y,x in cells});xs=sorted({x for y,x in cells})
    if len(ys)!=41 or len(xs)!=41 or len(cells)!=1681 or any((y,x) not in cells for y in ys for x in xs):
        raise ValueError("Expected complete bounded 41x41 raster")
    data=np.array([cells[y,x][1] for y in ys for x in xs])
    if not np.isfinite(data).all():raise ValueError("Invalid DEM values")
    lo=data.min(axis=0);hi=data.max(axis=0);span=hi-lo
    coords=(data-(lo+hi)/2)*np.array([32,32,8])/np.maximum(span,1e-12)
    indices=[cells[y,x][0] for y in ys for x in xs]
    return {"width":41,"height":41,"vertices":coords.tolist(),"row_indices":indices,"selected_vertex":indices.index(selected),"height_min_m":float(lo[2]),"height_max_m":float(hi[2]),"vertical_datum":layer["frame"],"source_sha256":layer["source"]["content_sha256"],"interpretation":"Original sample vertices, triangles linearly interpolate only adjacent raster cells; axes normalized independently. Elevation colors and texture are illustrative, not land cover."}
