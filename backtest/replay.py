"""Replay 2026 pass by pass, following PLAN.md.   python backtest/replay.py   (writes backtest/replay_2026.json)

For each pass the rules of teesta.build are applied to the passes up to that day only.
The last day must give the same state for every union as the published site, or the script stops.
"""
import datetime as dt, json, sys
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).parent))
from teesta import change as X, config as C, grid, passes as P
from teesta.build import River, baseline
from teesta.ml import data as D
from tune import big, truth

HERE = Path(__file__).parent; Y = 2026


def owner(a, ids, n):
    """Union of each marked pixel, as the site assigns it: a whole patch goes to the union that holds most of it."""
    l, k = ndi.label(a, X.EIGHT); at = l[a].astype("i8"); t = np.bincount(at * n + ids[a], minlength=(k + 1) * n).reshape(k + 1, n); t[:, 0] = 0
    out = np.zeros(a.shape, ids.dtype); out[a] = t.argmax(1)[at]; return out


def main():
    cat = D.catalogue(); use = [d for d in cat if cat[d]["coverage"] >= C.MIN_COVERAGE]; days = [d for d in use if d >= f"{Y}-04-01"]
    assert all(P.path(d).exists() for d in days), "passes are missing"
    r = River(cat); m = grid.mask(); U = grid.unions(); ids = grid.union_ids(); n = len(U) + 1; stable, old, _ = baseline(r, Y); area = np.maximum(1, np.bincount(ids[stable], minlength=n))
    dry = X.channel(r.get(r.season("dry", Y)), m).sum(); new, known = truth(Y); out = []; ever = np.zeros(m.shape, bool); done = ever
    count = lambda a, by=ids: np.concatenate([[0], np.bincount(by[a], minlength=n)[1:]])
    for d in days:
        r.cat = {k: v for k, v in cat.items() if k <= d}; r.w.pop(f"post{Y}", None); before = [x for x in use if x < d][-1]
        a, z = r.get(r.single(before)), r.get(r.single(d)); ok = r.get(d, 1) & r.get(before, 1); share = count(stable & z) / area; clear = float(X.channel(z, m).sum() / dry)
        post = r.season("post", Y); done = big(X.confirmed(stable & r.get(post, 1), r.get(post), m), m) if post else np.zeros(m.shape, bool)
        w = big(X.watch(stable & ok, [a, z], m, X.confirmed(stable & r.get(post, 1), r.get(post), m) if post else None), m)
        blind = (share > C.FLOOD_SHARE) | (clear < C.ROUGH_SHARE); own, wown = owner(done, ids, n), owner(w, ids, n); w &= ~blind[wown]; c, k = count(done, own), count(w, wown); ever |= w | done
        cs, ks = count(done & new, own), count(w & new, wown); ck, kk = count(done & known, own), count(w & known, wown)
        out.append(dict(date=d, satellite=cat[d]["satellite"], river_against_dry=round(clear, 2), unions={u.id: dict(state="confirmed" if c[i + 1] else "cannot_tell" if blind[i + 1] else "watch" if k[i + 1] else "no_change_seen",
              flooded=round(float(share[i + 1]), 3), confirmed_ha=round(c[i + 1] / 100, 1), watch_ha=round(k[i + 1] / 100, 1),
              known_ha=round((ck if c[i + 1] else kk)[i + 1] / 100, 1), backed_ha=round((cs if c[i + 1] else ks)[i + 1] / 100, 1)) for i, u in enumerate(U.itertuples())}))
        s = [q["state"] for q in out[-1]["unions"].values()]; print(d, {x: s.count(x) for x in ("confirmed", "watch", "cannot_tell", "no_change_seen")}, flush=True)
    live = {u["id"]: u["state"] for u in json.loads((C.OUT / "unions.json").read_text(encoding="utf8"))["unions"]}; mine = {k: v["state"] for k, v in out[-1]["unions"].items()}
    diff = {k: (live[k], mine[k]) for k in live if live[k] != mine[k]}; print("differs from the published site on the last day:", diff or "nowhere")
    if diff: raise SystemExit("the replay does not follow the live rules")
    real = count(new); missed = count(new & ~ever)
    (HERE / "replay_2026.json").write_text(json.dumps(dict(settings=dict(offset=C.WATER_OFFSET_DB, flood=C.FLOOD_SHARE, rough=C.ROUGH_SHARE, passes=2), days=out,
        sentinel2_new_river_ha={u.id: round(real[i + 1] / 100, 1) for i, u in enumerate(U.itertuples())}, never_marked_ha={u.id: round(missed[i + 1] / 100, 1) for i, u in enumerate(U.itertuples())}), indent=0))


if __name__ == "__main__": main()
