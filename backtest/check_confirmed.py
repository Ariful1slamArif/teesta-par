"""Check every published 2026 patch against Sentinel-2, over the whole river.   python backtest/check_confirmed.py

Two readings of "right", for each patch with at least 90% of its area seen in Nov-Dec of both years:
  water now       at least half is water in Sentinel-2 in Nov-Dec 2026
  new water       that, and at least half was land in Sentinel-2 a year before (land in most clear images)
  strict          at least half was land in EVERY clear image a year before and is joined to the channel now (PLAN.md)
"""
import json, sys
from pathlib import Path
import geopandas as gpd, numpy as np
from rasterio.features import rasterize
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).parent))
from teesta import config as C, grid
from teesta.ml import data as D
from tune import truth

m = grid.mask(); t, h, w = grid.frame(); todo = D.pairs(D.catalogue()); f = lambda y: [D.label(p) for p in todo if f"{y}-11-01" <= p["s2"] <= f"{y}-12-31"]


def water(year):
    n = np.zeros(m.shape, "uint8"); k = np.zeros(m.shape, "uint8"); c = 0
    for p in todo:
        if f"{year}-11-01" <= p["s2"] <= f"{year}-12-31": a = D.label(p); n += a == 1; k += a != D.IGNORE; c += 1
    return n, k, c


n0, k0, c0 = water(2025); n1, k1, c1 = water(2026); print(c0, "and", c1, "clear dates"); strict, _ = truth(2026)
g = gpd.read_file(C.OUT / "areas.geojson").to_crs(C.CRS); g = g[g.status == "confirmed"].reset_index(drop=True); N = len(g) + 1
ids = rasterize([(x, i + 1) for i, x in enumerate(g.geometry)], (h, w), transform=t, dtype="int32"); ids[~m] = 0
cnt = lambda a: np.bincount(ids[a], minlength=N)[1:]; size = cnt(ids > 0); known = (k0 > 0) & (k1 > 0); full = cnt(known) >= .9 * size
now = (2 * n1 >= k1) & known; land = (2 * n0 < k0) & known; tests = dict(water_now=cnt(now), new_water=cnt(now & land), strict=cnt(strict))
news = json.loads((Path(__file__).parent / "news_2026.json").read_text()); named = {u for e in news["unions"] + news["upazilas"] for u in e["unions"]}; near = g["union"].isin(named).values
kind = dict(all=full, reported_unions=full & near, other_unions=full & ~near, over_2_ha=full & (g.area_ha.values >= 2), under_2_ha=full & (g.area_ha.values < 2), older_land=full & (g.ground.values == "long_standing"), sandbar=full & (g.ground.values == "sandbar"))
out = {k: dict(patches=int(q.sum()), area_ha=round(float(size[q].sum() / 100)), **{a: dict(patches=int((v[q] >= .5 * size[q]).sum()), area_share=round(float(v[q].sum() / size[q].sum()), 3)) for a, v in tests.items()}) for k, q in kind.items()}
print("not seen well enough:", int((~full).sum()), "of", len(g)); [print(k, json.dumps(v)) for k, v in out.items()]
(Path(__file__).parent / "confirmed_2026.json").write_text(json.dumps(out, indent=1))
