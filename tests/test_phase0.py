"""Synthetic checks of the Phase 0 logic (made-up scenes, used only in tests)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "phase0"))
import numpy as np
from scipy import ndimage as ndi
from analyse import otsu, channel, patches, EIGHT

rng = np.random.default_rng(0)
LAND, WATER = -22.0, -40.0


def scene(edge, looks=4):
    """Land left of column `edge`, river to the right, with speckle."""
    m = np.zeros((300, 300), bool); m[:, edge:] = True
    db = np.where(m, WATER, LAND) + rng.normal(0, 5 / looks ** .5, m.shape)
    return ndi.median_filter(db, 3)


def lost(dry25, nd25, dry26, nd26):
    t = otsu(np.concatenate([dry25, nd25]).ravel())
    w = [x < t for x in (dry25, nd25, dry26, nd26)]
    old = channel(w[1] | w[2])
    loss = ndi.binary_opening(~(w[0] | w[1] | w[2]) & channel(w[3]), EIGHT)
    return patches(loss, ndi.distance_transform_edt(~old))


def test_real_retreat_is_measured():
    p = lost(scene(200), scene(200), scene(200), scene(190))      # 100 m retreat
    assert len(p) == 1 and 80 <= p[0][1] <= 110


def test_flood_that_recedes_is_not_erosion():
    # The September flood is never an input to `lasting`; after it drains the edge is back.
    assert lost(scene(200), scene(200), scene(200), scene(200)) == []


def test_sandbar_covered_only_at_higher_season_level_is_not_erosion():
    # land in February, but already under water the previous November
    assert lost(scene(200), scene(185), scene(200), scene(185)) == []


def test_isolated_field_water_is_not_channel():
    a = scene(200); b = a.copy(); b[50:70, 50:70] = WATER          # 4 ha pond, no river link
    assert lost(a, a, a, b) == []


def test_fast_paths_match_the_plain_versions():
    from analyse import middle, MIN_PATCH, RES
    loss = ndi.gaussian_filter(rng.normal(size=(300, 300)), 3) > .06
    dist = rng.random((300, 300)) * 40
    l, n = ndi.label(loss, EIGHT)
    plain = [(int((l == i).sum()), float(np.percentile(dist[l == i], 95) * RES))
             for i in range(1, n + 1) if (l == i).sum() >= MIN_PATCH]
    assert plain and patches(loss, dist) == plain
    s = rng.normal(size=(4, 50, 50)); s[0, :9] = np.nan
    assert np.array_equal(middle(s), np.nanmedian(s, 0))


def test_otsu_never_returns_an_end_bin():
    for seed in range(200):
        r = np.random.default_rng(seed)
        x = np.concatenate([r.normal(-19, 1.5, 3000), r.normal(-8, 3, 7000)]).astype("f4")
        assert -17 < otsu(x) < -10
