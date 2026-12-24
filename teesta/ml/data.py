"""Training data: one radar pass + the water seen by Sentinel-2 at most 3 days away.

    python -m teesta.ml.data 0/2 & python -m teesta.ml.data 1/2     download in two halves (optional)
    python -m teesta.ml.data                                        write data/cache/ml/tiles.npz

The split is by river section AND by year, so no place and no season is shared:
    train       sections 1, 3, 6    images up to March 2024
    validation  section 4           November 2024 to March 2025
    test        sections 2, 5       November 2025 onwards (includes Sentinel-1D, never seen in training)
Test tiles are corrected by hand (see teesta.ml.label) and never used to train or to choose settings.
"""
import collections, datetime as dt, json, sys, time
import numpy as np, rasterio, requests
from rasterio.warp import transform_geom
from scipy import ndimage as ndi
from shapely import union_all
from shapely.geometry import shape
from .. import change as X, config as C, grid, passes as P

S2 = "sentinel-2-l2a"
HERE = C.CACHE / "ml"
TILE = 128                          # 1.28 km
MAX_GAP, MAX_CLOUD, MIN_COVER = 3, 10, 0.9
SECTIONS = 6                        # equal parts from north-west to south-east
SPLIT = {"train": ((1, 3, 6), "2017-01-01", "2024-03-31"),
         "val": ((4,), "2024-11-01", "2025-03-31"),
         "test": ((2, 5), "2025-11-01", "2026-12-31")}
IGNORE = 255


def search(year):
    """Clear Sentinel-2 scenes of one dry season."""
    box = transform_geom(C.CRS, "EPSG:4326", grid.corridor().__geo_interface__); lon0, lat0, lon1, lat1 = shape(box).bounds
    body = {"collections": [S2], "bbox": [lon0, lat0, lon1, lat1], "limit": 250, "query": {"eo:cloud_cover": {"lt": MAX_CLOUD}},
            "datetime": f"{year}-11-01T00:00:00Z/{year + 1}-03-31T23:59:59Z"}
    url, out = f"{P.API}/stac/v1/search", []
    while url:
        r = requests.post(url, json=body, timeout=90); r.raise_for_status(); d = r.json(); out += d["features"]
        n = [x for x in d.get("links", []) if x["rel"] == "next"]
        url, body = (n[0]["href"], n[0].get("body", body)) if n else (None, None)
    return out


def pairs(catalogue):
    """[{s1, s2, satellite, scenes}], at most one Sentinel-2 date for each radar pass."""
    f = HERE / "pairs.json"
    if f.exists(): return json.loads(f.read_text())
    river = shape(transform_geom(C.CRS, "EPSG:4326", grid.corridor().__geo_interface__)); day = dt.date.fromisoformat
    radar = [d for d, e in catalogue.items() if e["coverage"] >= C.MIN_COVERAGE]; best = {}
    for year in range(C.FIRST_YEAR - 1, int(radar[-1][:4]) + 1):
        dates = collections.defaultdict(dict)
        for i in search(year): dates[i["properties"]["datetime"][:10]][i["id"].split("_T")[1][:5]] = i
        for d, scenes in dates.items():
            s = min(radar, key=lambda x: abs(day(x) - day(d))); gap = abs(day(s) - day(d)).days
            cover = union_all([shape(i["geometry"]).buffer(0) for i in scenes.values()]).intersection(river).area / river.area
            if gap > MAX_GAP or cover < MIN_COVER: continue
            if s in best and best[s]["gap"] <= gap: continue
            best[s] = dict(s1=s, s2=d, gap=gap, satellite=catalogue[s]["satellite"], scenes={t: dict(
                offset=1000 if float(i["properties"].get("s2:processing_baseline") or 0) >= 4 else 0,
                **{b: i["assets"][b]["href"] for b in ("B02", "B03", "B04", "B08", "B11", "SCL")}) for t, i in sorted(scenes.items())})
    out = [best[s] for s in sorted(best) if any(a <= s <= b for _, a, b in SPLIT.values())]
    HERE.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(out)); return out


def band(scenes, name):
    """One Sentinel-2 band on our 10 m grid, uint16, 0 = no data. SCL keeps its class numbers."""
    t, h, w = grid.frame(); out = np.zeros((h, w), "uint8" if name == "SCL" else "uint16")
    for s in scenes.values():
        for attempt in range(5):
            try:
                with rasterio.Env(**P.GDAL), rasterio.open(f"/vsicurl/{s[name]}?{P.token(S2)}") as f:
                    if f.crs != C.CRS: raise ValueError(f"unexpected projection {f.crs}")
                    got = P.read_blocks(f, lambda a: a.filled(0), out.dtype)
                break
            except rasterio.errors.RasterioError:
                if attempt == 4: raise
                time.sleep(3 * (attempt + 1))
        if got is None: continue
        a, st = got; k = round(st.a / C.RES)
        if k > 1: a = a.repeat(k, 0).repeat(k, 1)
        if name != "SCL" and s["offset"]: a = np.where(a > 0, np.maximum(a, s["offset"] + 1) - s["offset"], 0).astype("uint16")
        r, c = round((st.f - t.f) / C.RES), round((st.c - t.c) / C.RES)     # source row of our row 0; our column of source column 0
        y0, y1, x0, x1 = max(0, -r), min(h, a.shape[0] - r), max(0, c), min(w, a.shape[1] + c)
        if y1 <= y0 or x1 <= x0: continue
        part, new = out[y0:y1, x0:x1], a[y0 + r:y1 + r, x0 - c:x1 - c]; np.copyto(part, new, where=part == 0)
    return out


def water_label(green, swir, classes):
    """1 water, 0 land, 255 unknown. Water = MNDWI > 0; clouds, their surroundings and their shadows are unknown."""
    small = classes[::4, ::4]; cloud = np.isin(small, (8, 9, 10))
    near, far = (ndi.binary_dilation(cloud, X.EIGHT, iterations=n) if cloud.any() else cloud for n in (3, 38))   # 120 m, 1.5 km
    up = lambda a: a.repeat(4, 0).repeat(4, 1)[:classes.shape[0], :classes.shape[1]]
    bad = up(near) | (up(far) & (classes == 3)) | (green == 0) | (swir == 0) | np.isin(classes, (0, 1))
    return np.where(bad, IGNORE, green > swir).astype("uint8")


def label(pair):
    f = HERE / "labels" / f"{pair['s2']}.npy"; m = grid.mask()
    if not f.exists():
        v = water_label(*(band(pair["scenes"], b) for b in ("B03", "B11", "SCL")))[m]
        f.parent.mkdir(parents=True, exist_ok=True); np.save(f, v)
    out = np.full(m.shape, IGNORE, "uint8"); out[m] = np.load(f); return out


def remove_fields(wet, before, near):
    """January to March: irrigated rice fields hold water, and MNDWI calls them water.

    wet:    this image's label. before: water in any clear image of the previous Nov-Dec (1, 0 or 255 unknown).
    near:   within 300 m of that season's channel.
    Water that was land in Nov-Dec is a field (land) away from the channel, and unknown close to it.
    """
    new = (wet == 1) & (before != 1)
    return np.where(new, np.where((before == 0) & ~near, 0, IGNORE), wet).astype("uint8")


def last_autumn(year, todo):
    """(label, near the channel) from the clear Nov-Dec images of a year."""
    seen = None
    for p in todo:
        if not f"{year}-11-01" <= p["s2"] <= f"{year}-12-31": continue
        y = label(p); seen = y if seen is None else np.where((seen == 1) | (y == 1), 1, np.minimum(seen, y)).astype("uint8")
    if seen is None: return None
    m = grid.mask(); return seen, X.by_band(lambda a: ndi.binary_dilation(a, X.EIGHT, iterations=30), m, X.channel(seen == 1, m))


def radar_autumn(cat, year):
    """River in radar in Nov-Dec of a year; the live method starts from it to find the level in the dry season."""
    m = grid.mask(); q = np.zeros(m.shape, "uint8"); q[m] = X.combine([P.load(d) for d in P.choose(cat, year, C.POST)]); return X.water(q, m)[0]


def tile_grid():
    """[(row, column, section)] of tiles that lie at least half inside the corridor."""
    m = grid.mask(); h, w = (n // TILE for n in m.shape)
    share = m[:h * TILE, :w * TILE].reshape(h, TILE, w, TILE).mean((1, 3)); r, c = np.nonzero(share >= .5)
    along = (c + r).astype(float); order = np.argsort(along, kind="stable"); section = np.empty(len(r), int)
    section[order] = np.arange(len(r)) * SECTIONS // len(r) + 1
    edge = {s: along[section == s].max() for s in range(1, SECTIONS)}       # drop tiles that touch the next section
    keep = [not any(abs(a - e) < 1 for e in edge.values()) for a in along]
    return [(int(y) * TILE, int(x) * TILE, int(s)) for y, x, s, k in zip(r, c, section, keep) if k]


def part_of(date, section):
    return next((k for k, (sec, a, b) in SPLIT.items() if section in sec and a <= date <= b), None)


def download(shard=0, of=1):
    """Fetch every `of`-th pair. Run several shards at once to go faster (each needs about 0.7 GB of memory)."""
    cat = catalogue(); t0 = time.time()
    for p in pairs(cat)[shard::of]: P.fetch(p["s1"], cat[p["s1"]]["frames"]); label(p); print(p["s1"], round(time.time() - t0), "s", flush=True)


def catalogue():
    return P.saved_catalogue(dt.date.today().isoformat(), not (C.CACHE / "catalogue.json").exists())


def build():
    cat = catalogue(); todo = pairs(cat); tiles = tile_grid(); m = grid.mask(); held = (None, None, None)
    print(len(todo), "pairs,", len(tiles), "tile places,", collections.Counter(s for *_, s in tiles), flush=True)
    out = collections.defaultdict(list); t0 = time.time()
    for n, p in enumerate(todo, 1):
        P.fetch(p["s1"], cat[p["s1"]]["frames"]); codes = np.zeros(m.shape, "uint8"); codes[m] = P.load(p["s1"]); y = label(p); core = None
        if p["s2"][5:7] < "04":
            year = int(p["s2"][:4]) - 1
            if held[0] != year:
                held = (None,) * 3; autumn = last_autumn(year, todo); held = year, autumn, radar_autumn(cat, year) if autumn else None
            if held[1] is None: print(p["s1"], "skipped: no clear Nov-Dec image the year before", flush=True); continue
            y = remove_fields(y, *held[1]); core = held[2]
        try: base = X.water(codes, m, core)[2] - C.WATER_OFFSET_DB * 8      # the river's own level, in code units
        except ValueError as e: print(p["s1"], "skipped:", e, flush=True); continue
        for r, c, s in tiles:
            k = np.s_[r:r + TILE, c:c + TILE]; part = part_of(p["s1"], s); a, b = codes[k], y[k].copy(); b[a == 0] = IGNORE
            if part and (b != IGNORE).mean() >= .5:
                for name, v in dict(x=a.copy(), y=b, base=base, part=part, section=s, row=r, col=c, s1=p["s1"], s2=p["s2"], sat=p["satellite"]).items(): out[name].append(v)
        print(n, p["s1"], p["satellite"], f"river {(base - 1) / 8 - 30:.1f} dB, water {(y == 1).sum() / max(1, (y < 2).sum()):.3f}, unknown {(y[m] == IGNORE).mean():.2f}", round(time.time() - t0), "s", flush=True)
    np.savez_compressed(HERE / "tiles.npz", **{k: np.array(v) for k, v in out.items()}); print(collections.Counter(out["part"]))


if __name__ == "__main__":
    download(*map(int, sys.argv[1].split("/"))) if len(sys.argv) > 1 else build()
