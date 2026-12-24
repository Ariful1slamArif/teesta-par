"""Hand-corrected test tiles.

    python -m teesta.ml.label make              picks the tiles and writes labelling/test-tiles.html
    python -m teesta.ml.label take FILE.json    checks the saved file and stores it as data/labels/test_tiles.json
The starting label is the automatic Sentinel-2 one, never a model's answer, so no model gets a head start.
"""
import base64, io, json, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, rasterio
from rasterio.windows import from_bounds
from .. import config as C, grid, passes as P
from . import data as D

COUNT, SEED = 44, 2026
PICKED, DONE = C.ROOT / "data" / "labels" / "picked.json", C.ROOT / "data" / "labels" / "test_tiles.json"
PAGE = C.ROOT / "labelling" / "test-tiles.html"


def pick(z, count=COUNT, seed=SEED):
    """Random test tiles with both land and water, shared evenly over section and satellite, each place used once."""
    k = np.flatnonzero(z["part"] == "test"); y = z["y"][k]; known = (y != D.IGNORE).mean((1, 2)); wet = (y == 1).sum((1, 2)) / np.maximum(1, (y != D.IGNORE).sum((1, 2)))
    k = np.random.default_rng(seed).permutation(k[(known >= .97) & (wet >= .04) & (wet <= .85)])
    groups = {}; 
    for i in k: groups.setdefault((int(z["section"][i]), str(z["sat"][i])), []).append(int(i))
    out, used, keys = [], set(), sorted(groups)
    while len(out) < count and any(groups.values()):
        for g in keys:
            while groups[g] and len(out) < count:
                i = groups[g].pop(); place = int(z["row"][i]), int(z["col"][i])
                if place not in used: used.add(place); out.append(i); break
    return sorted(out, key=lambda i: (z["s1"][i], z["row"][i]))


def optical(scenes, row, col):
    """Five Sentinel-2 bands of one tile, as reflectance."""
    t, _, _ = grid.frame(); n = D.TILE; x, y = t.c + col * C.RES, t.f - row * C.RES; box = x, y - n * C.RES, x + n * C.RES, y; out = {}
    for b in ("B02", "B03", "B04", "B08", "B11"):
        img = np.zeros((n, n), "f4")
        for s in scenes.values():
            for attempt in range(5):
                try:
                    with rasterio.Env(**P.GDAL), rasterio.open(f"/vsicurl/{s[b]}?{P.token(D.S2)}") as f:
                        q = f.read(1, window=from_bounds(*box, f.transform), out_shape=(n, n), boundless=True, fill_value=0).astype("f4")
                    break
                except rasterio.errors.RasterioError:
                    if attempt == 4: raise
                    time.sleep(2 * (attempt + 1))
            img = np.where((img == 0) & (q > 0), np.maximum(q - s["offset"], 1), img)
        out[b] = img / 1e4
    return out


def png(rgb):
    from PIL import Image
    f = io.BytesIO(); Image.fromarray(rgb).save(f, "PNG"); return base64.b64encode(f.getvalue()).decode()


def stretch(*bands):
    """Same stretch for the three bands of a picture, so colours keep their meaning."""
    a = np.stack(bands, -1); lo, hi = np.percentile(a, (1, 99)); return (np.clip((a - lo) / max(hi - lo, 1e-3), 0, 1) ** .8 * 255).astype("uint8")


def make():
    z = {k: v for k, v in np.load(D.HERE / "tiles.npz").items()}; chosen = pick(z); pairs = {p["s1"]: p for p in D.pairs(D.catalogue())}
    def tile(i):
        o = optical(pairs[str(z["s1"][i])]["scenes"], int(z["row"][i]), int(z["col"][i])); radar = ((np.clip(P.decode(z["x"][i]), -22, -4) + 22) / 18 * 255); radar = np.nan_to_num(radar).astype("uint8")
        return dict(id=f"{z['s1'][i]}_{z['row'][i]}_{z['col'][i]}", date=str(z["s2"][i]), radar_date=str(z["s1"][i]), views=[png(stretch(o["B04"], o["B03"], o["B02"])), png(stretch(o["B11"], o["B08"], o["B03"])), png(np.repeat(radar[..., None], 3, -1))],
                    label=base64.b64encode(z["y"][i].tobytes()).decode())
    with ThreadPoolExecutor(8) as ex: tiles = list(ex.map(tile, chosen))
    PICKED.parent.mkdir(parents=True, exist_ok=True); PAGE.parent.mkdir(exist_ok=True)
    PICKED.write_text(json.dumps([dict(id=t["id"], section=int(z["section"][i]), satellite=str(z["sat"][i]), s2=t["date"], base=float(z["base"][i])) for t, i in zip(tiles, chosen)], indent=1))
    html = (C.ROOT / "teesta" / "ml" / "label.html").read_text(encoding="utf8").replace("/*TILES*/[]", json.dumps(tiles)).replace("/*N*/128", str(D.TILE))
    PAGE.write_text(html, encoding="utf8"); print(len(tiles), "tiles,", PAGE.stat().st_size // 1024, "KB,", PAGE)


def take(file):
    picked = {p["id"]: p for p in json.loads(PICKED.read_text())}; got = json.loads(open(file, encoding="utf8").read())["tiles"]; keep, moved = [], []
    for g in got:
        y = np.frombuffer(base64.b64decode(g["label"]), "uint8")
        if g["id"] not in picked or len(y) != D.TILE ** 2 or not np.isin(y, (0, 1, D.IGNORE)).all(): raise SystemExit(f"tile {g['id']} is not valid")
        if g["checked"]: keep.append(picked[g["id"]] | dict(label=g["label"], changed=g["changed"])); moved.append(g["changed"])
    if len(keep) < 40: raise SystemExit(f"only {len(keep)} tiles are marked done; at least 40 are needed")
    if not any(moved): raise SystemExit("no pixel was changed: these are still the automatic labels, not hand-corrected ones")
    DONE.write_text(json.dumps(keep)); print(f"{len(keep)} tiles saved; {np.mean(moved) / D.TILE ** 2:.1%} of pixels were changed by hand")


if __name__ == "__main__": make() if sys.argv[1:2] == ["make"] else take(sys.argv[2])
