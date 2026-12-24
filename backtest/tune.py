"""Tuning on 2024 and 2025, following PLAN.md.   python backtest/tune.py offset 1.5 2.5 | watch OFFSET"""
import itertools, json, sys
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from teesta import change as X, config as C, grid
from teesta.build import River, baseline
from teesta.ml import data as D

YEARS = (2024, 2025); HERE = Path(__file__).parent


def truth(year):
    """(new river, known) from Sentinel-2, on the corridor grid."""
    f = C.CACHE / "ml" / f"truth{year}.npz"; m = grid.mask()
    if not f.exists():
        todo = D.pairs(D.catalogue()); wet = {}
        for y in (year - 1, year):
            n = np.zeros(m.shape, "uint8"); k = np.zeros(m.shape, "uint8")
            for p in todo:
                if f"{y}-11-01" <= p["s2"] <= f"{y}-12-31": a = D.label(p); n += a == 1; k += a != D.IGNORE
            wet[y] = n, k
        (n0, k0), (n1, k1) = wet[year - 1], wet[year]; known = m & (k0 > 0) & (k1 > 0); now = known & (2 * n1 >= k1)
        new = X.clean(known & (n0 == 0) & X.channel(now, m), m); np.savez_compressed(f, new=np.packbits(new), known=np.packbits(known))
    z = np.load(f); u = lambda a: np.unpackbits(a, count=m.size).reshape(m.shape).astype(bool); return u(z["new"]), u(z["known"])


def big(a, m):
    """Only patches the site would show."""
    l, _ = ndi.label(a, X.EIGHT); s = np.bincount(l.ravel()); s[0] = 0; return (s >= C.MIN_PATCH_PX)[l]


def scores(tp, shown, real):
    p, r = tp / max(1, shown), tp / max(1, real); return dict(precision=round(p, 4), recall=round(r, 4), f05=round(1.25 * p * r / max(1e-9, .25 * p + r), 4), shown_ha=round(shown / 100), real_ha=round(real / 100))


def river(offset):
    C.WATER_OFFSET_DB = offset
    if offset != 2.5: C.METHOD = f"tune-{offset}"
    return River(D.catalogue())


def offsets(values):
    m = grid.mask()
    for o in values:
        r = river(o) if o != 2.5 else river(2.5); out = {}
        for y in YEARS:
            b, post = baseline(r, y), r.season("post", y); new, known = truth(y); c = big(X.confirmed(b[0] & r.get(post, 1), r.get(post), m), m) & known
            out[y] = scores(int((c & new).sum()), int(c.sum()), int(new.sum()))
        C.METHOD = "river-level-vv-2"; print(json.dumps(dict(offset=o, mean_f05=round(np.mean([v["f05"] for v in out.values()]), 4), **{str(k): v for k, v in out.items()})), flush=True)


def watch(offset):
    r = river(offset); m = grid.mask(); ids = grid.union_ids(); n = ids.max() + 1; grid_ = list(itertools.product((.05, .1, .2, .3, .5), (2, 3), (.4, .6, .8))); res = {g: {} for g in grid_}
    for y in YEARS:
        stable, old, _ = baseline(r, y); new, known = truth(y); dry = X.channel(r.get(r.season("dry", y)), m).sum(); area = np.maximum(1, np.bincount(ids[stable], minlength=n))
        dates = [d for d in r.cat if f"{y}-{C.MONSOON[0]}" <= d <= f"{y}-{C.MONSOON[1]}" and r.cat[d]["coverage"] >= C.MIN_COVERAGE]
        acc = {g: [0, 0, np.zeros(m.shape, bool)] for g in grid_}; chans = []
        for d in dates:
            w = r.get(r.single(d)); ch = X.channel(w, m); chans = (chans + [ch])[-3:]; share = np.bincount(ids[stable & w], minlength=n) / area; clear = ch.sum() / dry
            print(d, "river against dry season", round(float(clear), 2), "unions flooded over 20%:", int((share[1:] > .2).sum()), flush=True)
            for k in (2, 3):
                if len(chans) < k: continue
                a = stable & chans[-1]
                for c in chans[-k:-1]: a &= c
                a = big(X.clean(a, m), m) & known; hit = np.bincount(ids[a & new], minlength=n); shown = np.bincount(ids[a], minlength=n)
                for g in grid_:
                    if g[1] != k or clear < g[2]: continue
                    see = share <= g[0]; see[0] = False; acc[g][0] += int(hit[see].sum()); acc[g][1] += int(shown[see].sum()); acc[g][2] |= a & see[ids]
        for g, (tp, shown, ever) in acc.items():
            p = tp / max(1, shown); q = int((ever & new).sum()) / int(new.sum()); res[g][y] = dict(precision=round(p, 4), recall=round(q, 4), f05=round(1.25 * p * q / max(1e-9, .25 * p + q), 4))
    rows = sorted((dict(flood=g[0], passes=g[1], rough=g[2], mean_f05=round(np.mean([v["f05"] for v in s.values()]), 4), **{str(k): v for k, v in s.items()}) for g, s in res.items()), key=lambda q: -q["mean_f05"])
    (HERE / "tune_watch.json").write_text(json.dumps(rows, indent=1)); [print(json.dumps(q)) for q in rows[:6]]; print("present:", json.dumps(next(q for q in rows if (q["flood"], q["passes"], q["rough"]) == (.2, 2, .6))))


if __name__ == "__main__": offsets(map(float, sys.argv[2:])) if sys.argv[1] == "offset" else watch(float(sys.argv[2]))
