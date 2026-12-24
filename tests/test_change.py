"""Rules that separate erosion from flood, on made-up scenes (synthetic data is used only in tests)."""
import numpy as np, pytest
from teesta import change as X, passes as P

SHAPE = (600, 600)
MASK = np.ones(SHAPE, bool)
rng = np.random.default_rng(1)


def river(edge):
    """River to the right of column `edge`, land to the left."""
    w = np.zeros(SHAPE, bool); w[:, edge:] = True
    return w


BANK = river(400)
STABLE = X.stable_land(BANK, BANK, BANK, MASK)


def test_temporary_flood_never_becomes_confirmed():
    flood = river(250)                                   # 1.5 km of land under water for two passes
    assert X.watch(STABLE, [flood, flood], MASK).sum() > 80_000      # it is watched...
    assert X.confirmed(STABLE, BANK, MASK).sum() == 0                # ...and gone once the water drops


def test_land_that_stays_river_after_the_flood_is_confirmed():
    c = X.confirmed(STABLE, river(390), MASK)                        # 100 m retreat
    assert c.sum() == pytest.approx(600 * 10, rel=.02)
    assert X.distance(BANK, MASK)[c].max() == 100


def test_one_flooded_pass_is_not_enough_to_watch():
    assert X.watch(STABLE, [BANK, river(250)], MASK).sum() == 0
    assert X.watch(STABLE, [river(250)], MASK).sum() == 0


def test_flood_that_moves_between_passes_is_not_watched():
    a, b = BANK.copy(), BANK.copy(); a[:200, 300:] = True; b[400:, 300:] = True
    assert X.watch(STABLE, [a, b], MASK).sum() == 0


def test_ponds_and_wet_fields_are_not_river():
    pond = BANK.copy(); pond[100:125, 100:125] = True                # 6 ha, not joined to the river
    assert X.confirmed(STABLE, pond, MASK).sum() == 0
    assert X.watch(STABLE, [pond, pond], MASK).sum() == 0


@pytest.mark.parametrize("which", [0, 1, 2])
def test_land_must_be_dry_in_all_three_baselines(which):
    base = [BANK, BANK, BANK]; base[which] = river(380)              # sandbar covered once before
    assert X.confirmed(X.stable_land(*base, MASK), river(380), MASK).sum() == 0


def test_missing_pixels_are_never_called_erosion():
    valid = MASK.copy(); valid[:, 380:400] = False
    assert X.confirmed(X.stable_land(BANK, BANK, BANK, valid), river(380), MASK).sum() == 0


def test_confirmed_land_is_not_also_watched():
    new = river(380); c = X.confirmed(STABLE, new, MASK)
    assert X.watch(STABLE, [new, new], MASK, c).sum() == 0


def test_flood_share():
    area = np.zeros(SHAPE, bool); area[:300] = True
    assert X.flooded(STABLE, river(200), area) == pytest.approx(.5)
    assert X.flooded(STABLE, BANK, area) == 0


def test_result_does_not_depend_on_band_edges():
    tall = (3400, 500); m = np.ones(tall, bool); a = np.zeros(tall, bool); a[:, 300:] = True
    b = a.copy(); b[1400:1620, 270:] = True                          # crosses the 1500-row band edge
    c = X.confirmed(X.stable_land(a, a, a, m), b, m)
    assert c.sum() == pytest.approx(220 * 30, abs=8)


def radar(w, looks=4):
    db = np.where(w, -20, -8) + rng.normal(0, 4.5 / looks ** .5, SHAPE)
    return P.encode(10 ** (db / 10))


def test_water_from_noisy_radar():
    w, valid, _ = X.water(radar(BANK), MASK)
    assert valid.all() and (w == BANK).mean() > .995


def test_missing_radar_stays_missing():
    q = radar(BANK); q[:50] = 0
    w, valid, _ = X.water(q, MASK)
    assert not valid[:50].any() and not w[:50].any()


def test_median_ignores_missing_passes():
    a = np.array([10, 0, 0], "uint8"); b = np.array([20, 30, 0], "uint8"); c = np.array([30, 50, 0], "uint8")
    assert X.combine([a, b, c]).tolist() == [20, 40, 0]


def test_encoding_round_trip():
    db = np.array([-28., -17.5, -3.], "f4")
    assert np.allclose(P.decode(P.encode(10 ** (db / 10))), db, atol=.0626)
    assert P.encode(np.array([np.nan]))[0] == 0


def test_partial_pass_is_never_chosen():
    cat = {"2026-11-10": {"coverage": .06}, "2026-11-22": {"coverage": 1.0}, "2026-06-01": {"coverage": 1.0}}
    assert P.choose(cat, 2026, ("11-05", "12-31", 4)) == ["2026-11-22"]


def test_land_age_window_is_the_same_length_every_year(monkeypatch):
    from teesta import build, config as C, grid
    monkeypatch.setattr(grid, "mask", lambda: MASK)

    class Fake:
        def __init__(self): self.asked = []
        def season(self, kind, y): self.asked.append((kind, y)); return "k"
        def get(self, key): return BANK
    n = set()
    for y in (2020, 2023, 2026):
        r = Fake(); build.recent_water(r, y); n.add(len(r.asked))
        assert min(a[1] for a in r.asked) == y - 3 and ("post", y) not in r.asked
    assert n == {7}
    assert build.recent_water(Fake(), 2019) is None


def test_sand_is_not_water():
    """Three groups with little water: a two-group split would swallow the sand."""
    w = river(540); db = np.where(w, -20., -8.); db[:, 400:540] = -13.5
    q = P.encode(10 ** ((db + rng.normal(0, 1.5, SHAPE)) / 10))
    for core in (None, river(550)):
        got, _, t = X.water(q, MASK, core)
        assert got[:, 400:538].mean() < .01 and got[:, 542:].mean() > .97


def test_unbelievable_threshold_is_an_error():
    with pytest.raises(ValueError): X.water(P.encode(10 ** (np.full(SHAPE, -8.) / 10)), MASK, river(400))
