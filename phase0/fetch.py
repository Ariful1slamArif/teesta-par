"""Download small windows of Sentinel-1 RTC and Sentinel-2 L2A around each area.

Source: Microsoft Planetary Computer (open, no account). Results are cached in
data/cache, so a rerun only fetches what is missing.
"""
import sys, time, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np, rasterio, requests
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.windows import Window
from shapely.geometry import box, shape
import geopandas as gpd
from common import CACHE, CRS, RES, S1, S2, boxes, control_boxes

API = "https://planetarycomputer.microsoft.com/api"
_tok, _lock = {}, threading.Lock()


def token(coll):
    with _lock:
        t, when = _tok.get(coll, (None, 0))
        if time.time() - when > 1200:
            r = requests.get(f"{API}/sas/v1/token/{coll}", timeout=60); r.raise_for_status()
            t = r.json()["token"]; _tok[coll] = (t, time.time())
        return t


def search(coll, start, end, bbox, query=None):
    body = {"collections": [coll], "bbox": bbox, "limit": 200,
            "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z"}
    if query: body["query"] = query
    r = requests.post(f"{API}/stac/v1/search", json=body, timeout=90); r.raise_for_status()
    return r.json()["features"]


def read(href, coll, b, resampling):
    w, h = (b[2] - b[0]) // RES, (b[3] - b[1]) // RES
    for attempt in range(4):
        try:
            src = rasterio.open(f"/vsicurl/{href}?{token(coll)}")
            t = src.transform
            if src.crs == CRS and src.res == (RES, RES) and (t.c - b[0]) % RES == 0 and (t.f - b[3]) % RES == 0:
                with src:  # same grid: read the exact pixels, no resampling
                    c, r = round((b[0] - t.c) / RES), round((t.f - b[3]) / RES)
                    if c + w <= 0 or r + h <= 0 or c >= src.width or r >= src.height:
                        return np.ma.masked_all((h, w), src.dtypes[0])
                    return src.read(1, window=Window(c, r, w, h), boundless=True, masked=True,
                                    fill_value=src.nodata if src.nodata is not None else 0)
            with src as d, WarpedVRT(
                    d, crs=CRS, transform=from_origin(b[0], b[3], RES, RES), width=w, height=h,
                    resampling=resampling, nodata=d.nodata if d.nodata is not None else 0) as v:
                return v.read(1, masked=True)
        except rasterio.errors.RasterioError:
            if attempt == 3: raise
            time.sleep(2 * (attempt + 1))


def job(path, coll, items, asset, b):
    """Merge the frames that cover box b; NaN where there is no data."""
    out = None
    for it in items:
        a = read(it["assets"][asset]["href"], coll, b,
                 Resampling.bilinear).astype("float32").filled(np.nan)
        out = a if out is None else np.where(np.isnan(out), a, out)
        if not np.isnan(out).any(): break
    if coll == "sentinel-1-rtc":
        out = 10 * np.log10(np.maximum(out, 1e-5))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    with open(tmp, "wb") as f:
        np.save(f, out.astype("float16" if "1-rtc" in coll else "float32"))
    tmp.replace(path)  # an interrupted run never leaves a half-written file
    return path


def plan(B, control=False):
    ll = {k: gpd.GeoSeries([box(*b)], crs=CRS).to_crs(4326).iloc[0] for k, b in B.items()}
    allbb = list(gpd.GeoSeries(ll.values()).total_bounds)
    jobs = []
    for orbit, roles in S1.items():
        if control and orbit != 114: continue
        for day in sorted({d for r, ds in roles.items() for d in ds if not (control and r == "event")}):
            items = [i for i in search("sentinel-1-rtc", day, day, allbb)
                     if i["properties"]["sat:relative_orbit"] == orbit]
            if not items: print("NO RADAR IMAGE", orbit, day); continue
            for a, g in ll.items():
                its = [i for i in items if shape(i["geometry"]).intersects(g)]
                for pol in ("vv", "vh"):
                    p = CACHE / "s1" / a / f"{orbit}_{day}_{pol}.npy"
                    if its and not p.exists(): jobs.append((p, "sentinel-1-rtc", its, pol, B[a]))
    for role, (s, e) in S2.items():
        feats = [i for i in search("sentinel-2-l2a", s, e, allbb, {"eo:cloud_cover": {"lt": 5}})
                 if "_T45" in i["id"]]
        for a, g in ll.items():
            days = {}
            for i in feats:
                if shape(i["geometry"]).intersects(g):
                    days.setdefault(i["properties"]["datetime"][:10], []).append(i)
            full = [d for d in sorted(days) if
                    __import__("shapely").union_all([shape(i["geometry"]) for i in days[d]]).buffer(1e-4).contains(g)]
            for d in full[-3:]:  # the three latest clear days in the same season
                for band in ("B03", "B04", "B08", "B11"):
                    p = CACHE / "s2" / a / f"{role}_{d}_{band}.npy"
                    if not p.exists(): jobs.append((p, "sentinel-2-l2a", days[d], band, B[a]))
    return jobs


def main():
    B = boxes(); jobs = plan(B)
    for k, b in control_boxes().items():
        B[k] = b; jobs += plan({k: b}, control=True)
    px = {a: (b[2]-b[0])*(b[3]-b[1])/1e8 for a, b in B.items()}
    print("million pixels per box", {k: round(v, 1) for k, v in px.items()}, "| reads", len(jobs), flush=True)
    if len(sys.argv) > 1:  # "s1" or "s2": fetch one source only, so both can run side by side
        jobs = [j for j in jobs if j[0].parent.parent.name == sys.argv[1]]
        print("only", sys.argv[1], len(jobs), flush=True)
    t = time.time(); bad = 0
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MULTIRANGE="YES",
                      GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_MAX_RETRY="3", CPL_VSIL_CURL_CHUNK_SIZE="65536",
                      CPL_VSIL_CURL_CACHE_SIZE="268435456", GDAL_CACHEMAX=512), \
         ThreadPoolExecutor(16) as ex:
        fs = {ex.submit(job, *j): j[0] for j in jobs}
        for n, f in enumerate(as_completed(fs), 1):
            if f.exception(): bad += 1; print("FAILED", fs[f].name, str(f.exception())[:120].split("?")[0], flush=True)
            if n % 40 == 0: print(n, "/", len(jobs), round(time.time() - t), "s", flush=True)
    print("done", len(jobs) - bad, "ok", bad, "failed", round(time.time() - t), "s")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
