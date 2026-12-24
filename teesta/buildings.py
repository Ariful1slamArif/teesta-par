"""Buildings close to new erosion. Counts use footprints mapped before the erosion, so they are estimates.

`python -m teesta.buildings 2026-12-16.0` rebuilds config/buildings.npz from Overture Maps (rarely needed; needs duckdb).
Sources inside Overture: OpenStreetMap, Google Open Buildings, Microsoft ML Buildings. ODbL.
"""
import sys
import numpy as np
from scipy import ndimage as ndi
from . import config as C, grid

FILE = C.CONFIG / "buildings.npz"
NEAR_M = 200


def points():
    """Row and column of every building in the river corridor."""
    z = np.load(FILE); return z["row"], z["col"]


def near(change, river, ids, count, rc=None):
    """Per union: buildings within NEAR_M of the changed land that are not themselves in the river now."""
    if not change.any(): return np.zeros(count + 1, int)
    row, col = rc or points(); far = NEAR_M // C.RES
    rows = np.flatnonzero(change.any(1)); lo, hi = max(rows[0] - far, 0), rows[-1] + far + 1; close = np.zeros(change.shape, bool)
    for a in range(lo, hi, 1000):   # in bands, to keep memory small
        p, q = max(a - far, 0), min(a + 1000 + far, change.shape[0]); part = change[p:q]
        if part.any(): close[a:min(a + 1000, q)] = (ndi.distance_transform_edt(~part) <= far)[a - p:a - p + 1000][:min(a + 1000, q) - a]
    hit = close[row, col] & ~river[row, col]
    return np.bincount(ids[row[hit], col[hit]], minlength=count + 1)


def fetch(release):
    import duckdb
    w, s, e, n = grid.unions().to_crs(4326).total_bounds
    c = duckdb.connect(); c.execute("install httpfs; load httpfs; set s3_region='us-west-2'; set memory_limit='1200MB'")
    d = c.execute(f"""select (bbox.xmin+bbox.xmax)/2 x, (bbox.ymin+bbox.ymax)/2 y
        from read_parquet('s3://overturemaps-us-west-2/release/{release}/theme=buildings/type=building/*.parquet')
        where bbox.xmin>{w} and bbox.xmax<{e} and bbox.ymin>{s} and bbox.ymax<{n}""").fetchnumpy()
    save(d["x"], d["y"], release)


def save(x, y, release):
    from pyproj import Transformer
    from rasterio.transform import rowcol
    X, Y = Transformer.from_crs(4326, C.CRS, always_xy=True).transform(x, y); t, h, w = grid.frame(); m = grid.mask()
    row, col = (np.asarray(v, dtype="int64") for v in rowcol(t, X, Y))
    ok = (row >= 0) & (row < h) & (col >= 0) & (col < w); row, col = row[ok], col[ok]; ok = m[row, col]; row, col = row[ok], col[ok]
    k = np.lexsort((col, row)); np.savez_compressed(FILE, row=row[k].astype("uint16"), col=col[k].astype("uint16"), release=release)
    print(len(k), "buildings,", FILE.stat().st_size // 1024, "KB")


if __name__ == "__main__": fetch(sys.argv[1])
