"""River edges per year (Nov-Dec images), for the stitched map. Reads the cached water masks."""
import json
import geopandas as gpd, numpy as np
from rasterio.features import shapes
from scipy import ndimage as ndi
from shapely.geometry import Polygon, shape
from . import change as X, config as C, grid

JOIN_M = 120        # braids closer than twice this are drawn as one river
MIN_ISLAND_M2 = 400_000


def edge(water, mask):
    """Outline of the joined river: outer banks plus large islands, smoothed."""
    t, _, _ = grid.frame(); river = X.channel(water, mask)
    n = JOIN_M // C.RES
    def close(a):
        d = ndi.distance_transform_edt(~a) <= n if a.any() else a
        return ndi.distance_transform_edt(np.pad(d, 1, constant_values=True))[1:-1, 1:-1] > n if d.any() else d
    joined = X.by_band(close, mask, river)
    out = []
    for g, _ in shapes(joined.astype("uint8"), joined, connectivity=8, transform=t):
        p = shape(g)
        if p.area < 300_000: continue
        p = Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area > MIN_ISLAND_M2])
        out.append(p.buffer(40).buffer(-80).buffer(40).simplify(12))
    return gpd.GeoSeries(out, crs=C.CRS)


def collection(r, last):
    """GeoJSON: one MultiLineString of river edges per year."""
    feats = []
    for y in range(C.FIRST_YEAR, last + 1):
        k = r.season("post", y)
        if not k: continue
        f = C.CACHE / "years" / f"edge_{C.METHOD}_{k}_{len(r.used[k])}_{r.used[k][-1]}.json"      # the same images give the same edge
        if f.exists(): feats.append(json.loads(f.read_text())); continue
        g = edge(r.get(k), grid.mask()).explode()
        lines = gpd.GeoSeries([ring for p in g for ring in (p.exterior, *p.interiors)], crs=C.CRS).to_crs(4326)
        feats.append({"type": "Feature", "properties": {"year": y, "images": r.used[k]}, "geometry": {
            "type": "MultiLineString", "coordinates": [[[round(a, 5), round(b, 5)] for a, b in l.coords] for l in lines]}})
        f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(feats[-1]))
    return {"type": "FeatureCollection", "features": feats}
