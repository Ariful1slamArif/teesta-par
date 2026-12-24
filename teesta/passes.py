"""Find Sentinel-1 passes and download only the river corridor.

Source: Sentinel-1 RTC (VV) on Microsoft Planetary Computer; no account or key is needed.
A pass is stored as uint8: 0 = no data, else (dB + 30) * 8 + 1, a step of 0.125 dB.
"""
import contextlib, json, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
import geopandas as gpd, numpy as np, rasterio, requests
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import Affine
from rasterio.warp import reproject, transform_geom
from rasterio.windows import Window
from shapely import union_all
from shapely.geometry import shape
from . import config as C, grid

API = "https://planetarycomputer.microsoft.com/api"
COLL = "sentinel-1-rtc"
READERS = 12
GDAL = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="60", GDAL_HTTP_MULTIRANGE="YES",
            CPL_VSIL_CURL_CACHE_SIZE="67108864", GDAL_CACHEMAX=64)
_tok, _lock = {}, threading.Lock()


def encode(power):
    db = 10 * np.log10(np.maximum(power, 1e-6))
    q = np.clip(np.round((db + 30) * 8) + 1, 1, 255)
    return np.where(np.isfinite(power), q, 0).astype("uint8")


def decode(q):
    return np.where(q == 0, np.nan, (q.astype("f4") - 1) / 8 - 30)


def token(collection=COLL):
    with _lock:
        if time.time() - _tok.get(collection, ("", 0))[1] > 1200:
            r = requests.get(f"{API}/sas/v1/token/{collection}", timeout=60); r.raise_for_status()
            _tok[collection] = r.json()["token"], time.time()
        return _tok[collection][0]


def catalogue(start, end):
    """{date: {"satellite": "S1D", "frames": [url, ...]}} for our track."""
    river = gpd.GeoSeries([grid.corridor()], crs=C.CRS).to_crs(4326).iloc[0]
    lon0, lat0, lon1, lat1 = river.bounds
    body = {"collections": [COLL], "bbox": [lon0, lat0, lon1, lat1], "limit": 250,
            "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z"}
    url, out = f"{API}/stac/v1/search", {}
    while url:
        for attempt in range(4):
            try: r = requests.post(url, json=body, timeout=90); r.raise_for_status(); break
            except requests.RequestException:
                if attempt == 3: raise
                time.sleep(5 * (attempt + 1))
        d = r.json()
        for i in d["features"]:
            p = i["properties"]
            if p["sat:relative_orbit"] != C.ORBIT or "vv" not in i["assets"]: continue
            e = out.setdefault(p["datetime"][:10], {"satellite": i["id"][:3], "frames": [], "_g": []})
            e["frames"].append(i["assets"]["vv"]["href"]); e["_g"].append(shape(i["geometry"]).buffer(0))
        nxt = [l for l in d.get("links", []) if l["rel"] == "next"]
        url, body = (nxt[0]["href"], nxt[0].get("body", body)) if nxt else (None, None)
    for e in out.values():  # a pass that misses part of the river must not enter a baseline
        e["coverage"] = round(union_all(e.pop("_g")).intersection(river).area / river.area, 3)
    return dict(sorted(out.items()))


def choose(dates, year, season):
    """The first passes of a season that cover the river, up to the season's limit."""
    a, b, n = season
    return [d for d in sorted(dates) if dates[d]["coverage"] >= C.MIN_COVERAGE and f"{year}-{a}" <= d <= f"{year}-{b}"][:n]


def path(date):
    return C.PASSES / f"{date}.npy"


def read_blocks(s, convert, dtype):
    """Read each source block that touches the river exactly once. Returns (pixels, transform) or None."""
    bs = s.block_shapes[0][0]
    shape_ = transform_geom(C.CRS, s.crs, grid.corridor().__geo_interface__)
    hit = rasterize([shape_], ((s.height + bs - 1) // bs, (s.width + bs - 1) // bs),
                    transform=s.transform * Affine.scale(bs), all_touched=True, dtype="uint8")
    if not hit.any(): return None
    rows, cols = np.flatnonzero(hit.any(1)), np.flatnonzero(hit.any(0)); r0, c0 = rows[0] * bs, cols[0] * bs
    src = np.zeros(((rows[-1] + 1) * bs - r0, (cols[-1] + 1) * bs - c0), dtype)
    todo, lock = [tuple(b) for b in np.argwhere(hit)], threading.Lock()

    def reader(first):  # each thread needs its own file handle
        with rasterio.Env(**GDAL), rasterio.open(s.name) if not first else contextlib.nullcontext(s) as f:
            while True:
                with lock:
                    if not todo: return
                    r, c = todo.pop()
                y, x = int(r) * bs, int(c) * bs
                win = Window(x, y, min(s.width - x, bs), min(s.height - y, bs))
                q = convert(f.read(1, window=win, masked=True))
                src[y - r0:y - r0 + q.shape[0], x - c0:x - c0 + q.shape[1]] = q
    with ThreadPoolExecutor(READERS) as ex:
        for f in [ex.submit(reader, i == 0) for i in range(READERS)]: f.result()
    return src, s.transform * Affine.translation(c0, r0)


def read_river(s):
    """One radar frame on our grid."""
    t, h, w = grid.frame(); m = grid.mask()
    got = read_blocks(s, lambda a: encode(a.astype("f4").filled(np.nan)), "uint8")
    if got is None: return np.zeros((h, w), "uint8")
    src, st = got
    dx, dy = (t.c - st.c) / C.RES, (st.f - t.f) / C.RES
    out = np.zeros((h, w), "uint8")
    if s.crs == C.CRS and dx == int(dx) and dy == int(dy):
        dx, dy = int(dx), int(dy)
        a, b = max(0, -dy), max(0, -dx); e, f = min(h, src.shape[0] - dy), min(w, src.shape[1] - dx)
        out[a:e, b:f] = src[a + dy:e + dy, b + dx:f + dx]
    else:  # other UTM zone: nearest pixel, at most half a pixel (5 m) off
        reproject(src, out, src_transform=st, src_crs=s.crs, dst_transform=t, dst_crs=C.CRS,
                  src_nodata=0, dst_nodata=0, resampling=Resampling.nearest)
    return np.where(m, out, 0)


def fetch(date, frames):
    if path(date).exists(): return date, None
    t, h, w = grid.frame(); m = grid.mask()
    img = np.zeros((h, w), "uint8")
    for href in frames:
        for attempt in range(5):
            try:
                with rasterio.Env(**GDAL), \
                     rasterio.open(f"/vsicurl/{href}?{token()}") as s:
                    img = np.where(img == 0, read_river(s), img)
                break
            except rasterio.errors.RasterioError:
                if attempt == 4: raise
                time.sleep(3 * (attempt + 1))
    vec = img[m]; C.PASSES.mkdir(parents=True, exist_ok=True)
    tmp = path(date).with_suffix(".part")
    with open(tmp, "wb") as f: np.save(f, vec)
    tmp.replace(path(date))
    return date, round(float((vec == 0).mean()), 4)


def fetch_all(wanted, workers=1):
    todo = {d: e for d, e in wanted.items() if not path(d).exists()}
    print(f"{len(wanted)} passes needed, {len(todo)} to download", flush=True); t0 = time.time(); bad = {}
    grid.mask()
    with ThreadPoolExecutor(workers) as ex:
        fs = {ex.submit(fetch, d, e["frames"]): d for d, e in todo.items()}
        for f in as_completed(fs):
            if f.exception(): bad[fs[f]] = str(f.exception()).split("?")[0][:120]; print("FAILED", fs[f], bad[fs[f]], flush=True)
            else: print(*f.result(), "missing share |", round(time.time() - t0), "s", flush=True)
    return bad


def load(date):
    return np.load(path(date))


def wanted(cat, first, last, monsoon_years=()):
    out = {}
    for y in range(first, last + 1):
        for s in (C.DRY, C.POST) + ((C.MONSOON,) if y in monsoon_years else ()):
            for d in choose(cat, y, s): out[d] = cat[d]
    return dict(sorted(out.items()))


def saved_catalogue(end, refresh=True):
    f = C.CACHE / "catalogue.json"
    if refresh or not f.exists():
        c = catalogue(f"{C.FIRST_YEAR}-01-01", end); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(c))
    return json.loads(f.read_text())
