"""Phase 0 test: is lasting bank loss visible in radar, above the noise?

Rules fixed before results were seen
- water  : VV+VH (dB, median of 3-4 images, 3x3 smoothed) below an Otsu threshold
- stable : land in dry season 2025 AND dry season 2026 AND Nov-Dec 2025
- lasting: stable land that is channel water in Nov-Dec 2026 (same season, after the flood)
- depth  : 95th percentile distance of a lost patch from the old channel edge
- noise  : same measurement in 1 km cells whose Sentinel-2 water edge did not move
- area passes if its deepest patch is >= 30 m AND > 2 x the worst noise cell
           AND at least half of that area's lasting loss is also seen by Sentinel-2
- GO     : at least 3 areas pass
"""
import csv, json, sys
from collections import defaultdict
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from common import CACHE, ROOT, RES, S1, S2, areas, boxes, control_boxes

# "sum" = the original rule (VV+VH). "vv" = revised rule, added after the first run showed
# that dry sand and water look alike in VH. Both are reported.
FEATURE = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("sum", "vv") else "sum"
OUT = ROOT / "phase0" / "results" / FEATURE; OUT.mkdir(parents=True, exist_ok=True)
MIN_PATCH, CHANNEL, CELL = 50, 1000, 100   # 0.5 ha, 10 ha, 1 km (in 10 m pixels)
EIGHT = np.ones((3, 3))


def otsu(x):
    h, e = np.histogram(x[np.isfinite(x)], 256, range=np.nanpercentile(x, [0.5, 99.5]))
    c = (e[1:] + e[:-1]) / 2; w = np.cumsum(h); m = np.cumsum(h * c)
    with np.errstate(all="ignore"):
        v = (m[-1] * w / w[-1] - m) ** 2 / (w * (w[-1] - w))
    v[(w == 0) | (w == w[-1])] = -1   # one class empty: rounding error / 0 would win
    return c[np.argmax(v)]


def middle(stack):
    """nanmedian, using the much faster plain median when nothing is missing."""
    stack = np.asarray(stack)
    if len(stack) == 1: return stack[0]
    with np.errstate(all="ignore"):
        m = np.median(stack, 0)
        bad = np.isnan(m)
        if bad.any(): m[bad] = np.nanmedian(stack[:, bad], 0)
    return m


def radar(area, orbit, dates):
    use = [d for d in dates if (CACHE / "s1" / area / f"{orbit}_{d}_vh.npy").exists()]
    if not use: return None, 0
    f = CACHE / "comp" / area / f"{FEATURE}_{orbit}_{use[0]}_{len(use)}.npy"
    if f.exists(): return np.load(f), len(use)
    s = []
    for d in use:
        x = np.load(CACHE / "s1" / area / f"{orbit}_{d}_vv.npy").astype("f4")
        if FEATURE == "sum": x += np.load(CACHE / "s1" / area / f"{orbit}_{d}_vh.npy").astype("f4")
        s.append(x)
    m = ndi.median_filter(middle(s), 3)
    f.parent.mkdir(parents=True, exist_ok=True); np.save(f, m)
    return m, len(use)


def optical(area, role):
    b, days = {}, sorted({p.name.split("_")[1] for p in (CACHE / "s2" / area).glob(f"{role}_*.npy")})
    for k in ("B03", "B04", "B08", "B11"):
        x = np.stack([np.load(CACHE / "s2" / area / f"{role}_{d}_{k}.npy") for d in days])
        x[x == 0] = np.nan
        b[k] = np.clip((middle(x) - 1000) / 1e4, 1e-4, 1)   # baseline >= 04.00 offset
    b["water"] = (b["B03"] - b["B11"]) / (b["B03"] + b["B11"]) > 0
    b["ndvi"] = (b["B08"] - b["B04"]) / (b["B08"] + b["B04"])
    return b, days


def channel(w):
    l, n = ndi.label(w, EIGHT); s = np.bincount(l.ravel()); s[0] = 0
    return (s >= CHANNEL)[l]


def patches(loss, dist):
    l, n = ndi.label(loss, EIGHT)
    s = np.bincount(l.ravel(), minlength=n + 1)
    out, where = [], ndi.find_objects(l)
    for i in np.flatnonzero(s >= MIN_PATCH):
        if i:  # look only inside this patch's own bounding box
            w = where[i - 1]
            out.append((int(s[i]), float(np.percentile(dist[w][l[w] == i], 95) * RES)))
    return out


def main():
    B, G = boxes(), areas()
    roles = {(o, r): ds for o, rs in S1.items() for r, ds in rs.items() if r != "event"}
    roles |= {("ev", d): [d] for d in S1[114]["event"]}

    def load(a):
        ctl = a not in G
        o, days = {}, {}
        for r in S2: o[r], days[r] = optical(a, r)
        near = ndi.distance_transform_edt(~channel(o["nd25"]["water"])) <= 100
        x = dict(o=o, days=days, near=near)
        for k, ds in roles.items():
            if not (ctl and k[0] != 114): x[k] = radar(a, 114 if k[0] == "ev" else k[0], ds)
        return x

    # pass 1: one threshold per period, from pixels within 1 km of the channel
    pool, days, counts = defaultdict(list), {}, {}
    for a in B:
        x = load(a); days[a] = x["days"]; counts[a] = {str(k): x[k][1] for k in roles}
        for k in roles:
            if x[k][0] is not None: pool[k].append(x[k][0][x["near"]][::4])
    T = {k: float(otsu(np.concatenate(v))) for k, v in pool.items()}; del pool, x
    keys = list(T)

    B |= control_boxes()   # noise only; they do not influence the thresholds
    noise, rows, timing = [], [], {}
    for a in B:
        print('area', a, flush=True); x = load(a)
        W = {k: x[k][0] < T[k] for k in keys if k in x and x[k][0] is not None}
        nan = np.any([~np.isfinite(x[114, r][0]) for r in ("dry25", "nd25", "dry26", "nd26")], 0)
        old = channel(W[114, "nd25"] | W[114, "dry26"])
        stable = ~(W[114, "dry25"] | W[114, "dry26"] | W[114, "nd25"]) & ~nan
        new = channel(W[114, "nd26"])
        loss = ndi.binary_opening(stable & new, EIGHT)
        dist = ndi.distance_transform_edt(~old)
        s25, s26 = x["o"]["nd25"]["water"], x["o"]["nd26"]["water"]
        poly = None if a not in G else rasterize([G[a]], loss.shape, transform=from_origin(B[a][0], B[a][3], RES, RES)).astype(bool)

        # noise cells: chosen by Sentinel-2 only
        edge = s25 ^ ndi.binary_erosion(s25, EIGHT)
        H, Wd = loss.shape
        for i in range(0, H - CELL + 1, CELL):
            for j in range(0, Wd - CELL + 1, CELL):
                c = np.s_[i:i + CELL, j:j + CELL]
                f, e = s25[c].mean(), edge[c].sum()
                if not (0.05 < f < 0.7) or e < 80 or nan[c].any(): continue
                shift = (s25[c] ^ s26[c]).sum() / e * RES
                if shift <= 5:
                    p = patches(loss[c], dist[c])
                    noise.append(dict(area=a, x=B[a][0] + (j + 50) * RES, y=B[a][3] - (i + 50) * RES,
                        s2_shift_m=round(shift, 1),
                        radar_shift_m=round(float((W[114, "nd25"][c] ^ W[114, "nd26"][c]).sum() / e * RES), 1),
                        false_loss_ha=round(sum(q[0] for q in p) / 100, 2),
                        false_depth_m=round(max([q[1] for q in p], default=0))))

        if poly is None: continue
        L = loss & poly
        keep, n = ndi.label(L, EIGHT); s = np.bincount(keep.ravel(), minlength=n + 1); s[0] = 0
        L = (s >= MIN_PATCH)[keep]; p = patches(L, dist); tot = max(L.sum(), 1)
        w150 = W.get((150, "nd26")); l150 = W.get((150, "nd25"))
        rows.append(dict(area=a, loss_ha=round(float(L.sum()) / 100, 1), patches=len(p),
            patches_30m=sum(q[1] >= 30 for q in p), deepest_m=round(max([q[1] for q in p], default=0)),
            s2_agree_pct=round(100 * (L & ~s25 & s26).sum() / tot),
            s2_after_water_pct=round(100 * (L & s26).sum() / tot),
            orbit150_agree_pct=round(100 * (L & w150 & ~l150).sum() / tot) if w150 is not None else None,
            was_vegetated_pct=round(100 * (L & (x["o"]["nd25"]["ndvi"] > 0.3)).sum() / tot),
            sept_loss_ha=round((L & ~W["ev", "2026-08-30"] & W["ev", "2026-09-23"] & W["ev", "2026-10-05"]).sum().item() / 100, 1),
            strict_loss_ha=round((L & ~s25 & s26).sum().item() / 100, 1)))
        timing[a] = {d: round(100 * float((L & W["ev", d]).sum() / tot)) for d in S1[114]["event"] if ("ev", d) in W}
        s2l = patches(ndi.binary_opening(~s25 & channel(s26) & poly, EIGHT), ndi.distance_transform_edt(~channel(s25)))
        both = patches(ndi.binary_opening(L & ~s25 & s26, EIGHT), np.minimum(dist, ndi.distance_transform_edt(~channel(s25))))
        rows[-1]["both_patches_30m"] = sum(q[1] >= 30 for q in both)
        rows[-1]["both_deepest_m"] = round(max([q[1] for q in both], default=0))
        rows[-1]["s2_alone_loss_ha"] = round(sum(q[0] for q in s2l) / 100, 1)
        rows[-1]["s2_alone_deepest_m"] = round(max([q[1] for q in s2l], default=0))
        acc = {r: round(100 * float((W[114, r] == x["o"][r]["water"])[x["near"]].mean()), 1) for r in S2}
        rows[-1]["radar_vs_s2_pct"] = f"{acc['nd25']}/{acc['nd26']}"
        x.update(L=L, poly=poly)
        rgb = {r: np.dstack([np.clip(np.nan_to_num(x["o"][r][k]) / m, 0, 1) for k, m in (("B08", .45), ("B04", .25), ("B03", .25))]) for r in S2}
        fig, ax = plt.subplots(1, 4, figsize=(20, 5.6 * min(1.6, x["L"].shape[0] / x["L"].shape[1])), layout="constrained")
        ims = [(rgb["nd25"], f"Sentinel-2, Nov-Dec 2025"), (rgb["nd26"], "Sentinel-2, Nov-Dec 2026"),
               (x[114, "nd25"][0], "Radar, Nov-Dec 2025"), (x[114, "nd26"][0], "Radar, Nov-Dec 2026")]
        for k, (im, t) in enumerate(ims):
            ax[k].imshow(im, **({} if im.ndim == 3 else dict(cmap="gray", vmin=-50 if FEATURE == "sum" else -24, vmax=-18 if FEATURE == "sum" else -5)), interpolation="antialiased")
            ax[k].contour(x["poly"], [0.5], colors="#FFBF2E", linewidths=.7)
            if k in (1, 3): ax[k].contour(x["L"], [0.5], colors="#ff2050", linewidths=1)
            ax[k].set_title(t, fontsize=13); ax[k].set_axis_off()
        ax[0].plot([40, 240], [x["L"].shape[0] - 40] * 2, "w-", lw=4); ax[0].text(40, x["L"].shape[0] - 60, "2 km", color="w", fontsize=12)
        r = rows[-1]
        fig.suptitle(f"{a}: {r['loss_ha']} ha lasting loss (red outline), deepest patch {r['deepest_m']} m, {r['s2_agree_pct']}% also seen by Sentinel-2", fontsize=15)
        fig.savefig(OUT / f"{a.lower().replace(' ', '_')}.png", dpi=95); plt.close(fig)

    worst = max([n["false_depth_m"] for n in noise], default=None)
    for r in rows:
        r["pass"] = bool(noise and r["deepest_m"] >= 30 and r["deepest_m"] > 2 * worst and r["s2_agree_pct"] >= 50)
    go = len(noise) >= 5 and sum(r["pass"] for r in rows) >= 3

    for name, data in (("table.csv", rows), ("noise.csv", noise)):
        if data:
            with open(OUT / name, "w", newline="") as f:
                w = csv.DictWriter(f, data[0].keys()); w.writeheader(); w.writerows(data)
    json.dump(dict(go=go, worst_noise_depth_m=worst, noise_cells=len(noise), thresholds={str(k): round(v, 2) for k, v in T.items()},
                   s2_days=days, radar_images=counts,
                   timing_pct_already_water=timing), open(OUT / "summary.json", "w"), indent=1)

    for r in rows: print(*[f'{k}={v}' for k, v in r.items()])
    d = np.array([n["false_depth_m"] for n in noise]); rs = np.array([n["radar_shift_m"] for n in noise])
    print("noise cells", len(noise), "false depth: median", np.median(d) if len(d) else None, "worst", worst,
          "| cells with any false loss", int((d > 0).sum()), "| radar edge shift median/max", (np.median(rs), rs.max()) if len(d) else None)
    print("timing", json.dumps(timing)); print("thresholds", T); print("GO" if go else "NO-GO", sum(r["pass"] for r in rows), "areas pass")


if __name__ == "__main__":
    main()
