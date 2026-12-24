"""Scores, and the rule for replacing the simple method. The rule was written before any model was trained.

The model goes live only if, on the hand-corrected test tiles, all of these hold:
    1. F1 for water is at least 0.03 higher than the simple method
    2. the 95% interval of that gain (tiles resampled 2000 times) stays above 0
    3. on Sentinel-1D tiles alone, F1 is not lower than the simple method
    4. precision is at most 0.02 lower, because false water becomes false erosion
Otherwise the simple method stays live and the README says so.
"""
import numpy as np
from scipy import ndimage as ndi
from .. import config as C

IGNORE = 255
GAIN, PRECISION_DROP = 0.03, 0.02


def simple(codes, base):
    """The live method on one tile: 3x3 median, then river level + a fixed offset."""
    return (codes > 0) & (ndi.median_filter(codes, 3) <= base + C.WATER_OFFSET_DB * 8)


def counts(pred, truth):
    """Per tile: true water found, false water, missed water."""
    ok = truth != IGNORE; t = truth == 1; ax = (1, 2)
    return np.stack([(pred & t & ok).sum(ax), (pred & ~t & ok).sum(ax), (~pred & t & ok).sum(ax)], 1)


def summary(c):
    tp, fp, fn = np.asarray(c).reshape(-1, 3).sum(0)
    return dict(precision=round(float(tp / max(1, tp + fp)), 4), recall=round(float(tp / max(1, tp + fn)), 4), f1=round(float(2 * tp / max(1, 2 * tp + fp + fn)), 4))


def gain(new, old, rounds=2000, seed=0):
    """F1 gain and its 95% interval, resampling whole tiles because pixels in a tile are alike."""
    f = lambda c: 2 * c[..., 0] / np.maximum(1, 2 * c[..., 0] + c[..., 1] + c[..., 2])
    k = np.random.default_rng(seed).integers(0, len(new), (rounds, len(new))); d = f(new[k].sum(1)) - f(old[k].sum(1))
    return round(float(f(new.sum(0)) - f(old.sum(0))), 4), [round(float(v), 4) for v in np.percentile(d, (2.5, 97.5))]


def verdict(new, old, is_1d):
    g, (lo, hi) = gain(new, old); a, b = summary(new), summary(old); d1, d0 = summary(new[is_1d]), summary(old[is_1d])
    rules = {"f1_gain": g >= GAIN, "interval_above_0": lo > 0, "not_worse_on_1d": bool(is_1d.any()) and d1["f1"] >= d0["f1"], "precision_kept": a["precision"] >= b["precision"] - PRECISION_DROP}
    return dict(model=a, simple=b, model_1d=d1, simple_1d=d0, f1_gain=g, interval=[lo, hi], tiles=len(new), tiles_1d=int(is_1d.sum()), rules=rules, go_live=all(rules.values()))
