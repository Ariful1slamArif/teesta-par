"""Water masks and the rules that separate erosion from flood.

stable land : land in both of the last two dry seasons and in last year's Nov-Dec images
watch       : stable land joined to the channel, under water in the last 2 passes (may be flood)
confirmed   : stable land that is still river after the level has dropped (Nov-Dec)
cannot tell : wide flooding, or a river too rough for radar to see, in the latest pass

Work is done in row bands, because the whole river does not fit in a small computer's memory.
All 2-D arguments are full-frame arrays; `None` bands are never needed in tests.
"""
import numpy as np
from scipy import ndimage as ndi
from . import config as C

EIGHT = np.ones((3, 3), bool)
BAND, MARGIN = 1500, 300


def bands(mask):
    """Yield (outer window, inner window inside it, target window) covering `mask`."""
    h, w = mask.shape
    for r in range(0, h, BAND):
        a, b = max(0, r - MARGIN), min(h, r + BAND + MARGIN)
        cols = np.flatnonzero(mask[a:b].any(0))
        if not len(cols): continue
        c0, c1 = cols[0], cols[-1] + 1
        e = min(h, r + BAND)
        yield np.s_[a:b, c0:c1], np.s_[r - a:e - a, :], np.s_[r:e, c0:c1]


def by_band(f, mask, *arrays, dtype=bool):
    out = np.zeros(mask.shape, dtype)
    for outer, inner, target in bands(mask):
        out[target] = f(*(a[outer] for a in arrays))[inner]
    return out


def otsu(codes):
    """Threshold between dark and bright from encoded radar values (0 = no data)."""
    h = np.bincount(codes.ravel(), minlength=256)[1:].astype("f8")
    v = np.arange(1, 256); w = np.cumsum(h); m = np.cumsum(h * v)
    with np.errstate(all="ignore"):
        s = (m[-1] * w / w[-1] - m) ** 2 / (w * (w[-1] - w))
    s[(w == 0) | (w == w[-1])] = -1
    return int(v[np.argmax(s)])


def combine(stack):
    """Median of several passes, ignoring missing pixels."""
    s = np.stack(stack)
    out = np.median(s, 0)
    gap = (s == 0).any(0)
    if gap.any():
        x = np.where(s[:, gap] == 0, np.nan, s[:, gap].astype("f4"))
        with np.errstate(all="ignore"), __import__("warnings").catch_warnings():
            __import__("warnings").simplefilter("ignore")
            out[gap] = np.nan_to_num(np.nanmedian(x, 0))
    return np.round(out).astype("uint8")


def water(codes_2d, mask):
    """(water, valid, threshold) for one composite or pass."""
    smooth = by_band(lambda a: ndi.median_filter(a, 3), mask, codes_2d, dtype="uint8")
    valid = mask & (codes_2d > 0)
    t = otsu(smooth[valid])
    return valid & (smooth <= t), valid, t


def _big(w):
    l, n = ndi.label(w, EIGHT); s = np.bincount(l.ravel()); s[0] = 0
    return (s >= C.CHANNEL_PX)[l]


def channel(w, mask):
    return by_band(_big, mask, w)


def distance(old, mask):
    """Metres to the old channel, capped at the band margin."""
    f = lambda o: np.minimum(ndi.distance_transform_edt(~o) if o.any() else np.full(o.shape, 1e9), MARGIN) * C.RES
    return by_band(f, mask, old, dtype="f4")


def clean(change, mask):
    return by_band(lambda a: ndi.binary_opening(a, EIGHT), mask, change)


def stable_land(dry_before, dry_now, post_before, valid):
    return valid & ~(dry_before | dry_now | post_before)


def confirmed(stable, post_now, mask):
    return clean(stable & channel(post_now, mask), mask)


def watch(stable, last_two, mask, already=None):
    """Needs the last two passes, so one flooded image is never enough."""
    if len(last_two) < 2: return np.zeros(mask.shape, bool)
    c = stable & channel(last_two[-1], mask) & channel(last_two[-2], mask)
    if already is not None: c &= ~by_band(lambda a: ndi.binary_dilation(a, EIGHT), mask, already)
    return clean(c, mask)


def flooded(stable, latest, area):
    """Share of an area's stable land that is under water in the latest pass."""
    n = int((stable & area).sum())
    return float((stable & area & latest).sum()) / n if n else 0.0
