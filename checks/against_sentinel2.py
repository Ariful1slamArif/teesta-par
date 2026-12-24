"""Compare radar water masks and 2026 erosion patches with clear Sentinel-2 images.

Uses the Phase 0 Sentinel-2 windows (Nov-Dec 2025 and 2026) around the reported areas.
Sentinel-2 water = MNDWI > 0. It is a good reference, not perfect truth.
"""
import sys
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "phase0")]
from common import CACHE, boxes
from teesta import change as X, config as C, grid, passes as P


def s2(area, role):
    b = {}
    for k in ("B03", "B11"):
        x = np.stack([np.load(f) for f in sorted((CACHE / "s2" / area).glob(f"{role}_*_{k}.npy"))])
        b[k] = np.clip(np.median(x, 0) - 1000, 1, None)
    return b["B03"] > b["B11"]


def code(db): return round((db + 30) * 8) + 1


def main():
    t, h, w = grid.frame(); m = grid.mask(); cat = P.saved_catalogue("2026-12-24", False); smooth = {}
    seen = np.zeros((h, w), bool); opt = {r: np.zeros((h, w), bool) for r in ("nd25", "nd26")}
    for area, b in boxes().items():
        r0, c0 = int((t.f - b[3]) / 10), int((b[0] - t.c) / 10); H, W = (b[3] - b[1]) // 10, (b[2] - b[0]) // 10
        a, e, c, d = max(r0, 0), min(r0 + H, h), max(c0, 0), min(c0 + W, w); k = np.s_[a:e, c:d]; q = np.s_[a - r0:e - r0, c - c0:d - c0]
        seen[k] = True
        for r in opt: opt[r][k] = s2(area, r)[q]
    seen &= m
    for r, y in (("nd25", 2025), ("nd26", 2026)):
        x = np.zeros((h, w), "uint8"); x[m] = X.combine([P.load(d) for d in P.choose(cat, y, C.POST)])
        smooth[r] = X.by_band(lambda a: ndi.median_filter(a, 3), m, x, dtype="uint8")
        s, o = smooth[r][seen], opt[r][seen]
        print(f"\nNov-Dec {y}: Sentinel-2 water share {o.mean():.3f}; our cut {(X.cut_from_river(np.where(m, smooth[r], 0)) - 1) / 8 - 30:.1f} dB")
        for db in (-13, -14, -15, -16, -16.5, -17, -18):
            p = s <= code(db); tp = (p & o).sum()
            print(f"  {db:6} dB  precision {tp / p.sum():.3f}  recall {tp / o.sum():.3f}  F1 {2 * tp / (p.sum() + o.sum()):.3f}")
    np.savez_compressed(CACHE / "s2_masks.npz", seen=np.packbits(seen), **{r: np.packbits(v) for r, v in opt.items()})


def erosion():
    """How much of the published 2026 erosion does Sentinel-2 also see, and how much does radar miss?"""
    import json
    import geopandas as gpd
    from rasterio.features import rasterize
    t, h, w = grid.frame(); z = np.load(CACHE / "s2_masks.npz")
    seen, a, b = (np.unpackbits(z[k], count=h * w).reshape(h, w).astype(bool) for k in ("seen", "nd25", "nd26"))
    g = gpd.read_file(C.OUT / "areas.geojson").to_crs(C.CRS); g = g[g.status == "confirmed"].reset_index()
    ids = rasterize([(x, i + 1) for i, x in enumerate(g.geometry)], (h, w), transform=t, dtype="int32")
    ids[~seen] = 0; n = np.bincount(ids.ravel(), minlength=len(g) + 1)[1:]
    cnt = lambda m: np.bincount(ids[m], minlength=len(g) + 1)[1:]
    now, both = cnt(b), cnt(b & ~a); full = n >= .9 * g.area_ha * 100
    print(f"\n2026 patches inside the checked windows: {full.sum()} of {len(g)}, {n.sum() / 100:.0f} ha")
    print(f"  under water in Sentinel-2 now: {now.sum() / n.sum():.1%} of area")
    print(f"  and land in Sentinel-2 a year ago: {both.sum() / n.sum():.1%} of area")
    good = both[full] >= .5 * n[full]
    print(f"  patches at least half confirmed: {good.sum()} of {full.sum()} ({good.mean():.1%})")
    for k in ("ground", "kind"):
        for v in sorted(g[k].unique()):
            q = (full & (g[k] == v)).values
            print(f"    {v}: {(both[q] >= .5 * n[q]).sum()} of {q.sum()}")
    m = grid.mask(); loss = X.clean(~a & X.channel(b & m, m) & seen, m); l, k = ndi.label(loss, X.EIGHT)
    size = np.bincount(l.ravel()); size[0] = 0; loss = (size >= C.MIN_PATCH_PX)[l]
    print(f"  Sentinel-2 alone sees {loss.sum() / 100:.0f} ha of new river; radar patches cover {(loss & (ids > 0)).sum() / loss.sum():.1%} of it")
    print("  (radar deliberately leaves out land that was water in either of the last two dry seasons)")


if __name__ == "__main__":
    main(); erosion()
