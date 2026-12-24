import numpy as np, pytest
from teesta.ml import data as D, score as S


def test_splits_share_no_section_and_no_season():
    parts = list(D.SPLIT.values())
    for i, (sa, a0, a1) in enumerate(parts):
        for sb, b0, b1 in parts[i + 1:]: assert not set(sa) & set(sb) and (a1 < b0 or b1 < a0)
    assert D.part_of("2026-12-04", 2) == "test" and D.part_of("2026-12-04", 1) is None and D.part_of("2022-01-01", 2) is None


def test_label_marks_clouds_and_their_shadows_unknown():
    g, s = np.full((400, 400), 900, "uint16"), np.full((400, 400), 1500, "uint16"); g[:, 200:], s[:, 200:] = 1500, 300
    c = np.full((400, 400), 5, "uint8"); c[:, 200:] = 6; c[:40, :40] = 9; c[60:70, 60:70] = 3; c[390:, :10] = 0
    y = D.water_label(g, s, c)
    assert y[0, 0] == 255 and y[65, 65] == 255 and y[395, 5] == 255 and y[200, 100] == 0 and y[200, 300] == 1
    c[:40, :40] = 5; assert D.water_label(g, s, c)[65, 65] == 0         # dark ground with no cloud near is not a shadow


def test_unknown_pixels_never_count():
    t = np.array([[[1, 0], [255, 255]]], "uint8"); assert S.counts(np.ones((1, 2, 2), bool), t).tolist() == [[1, 1, 0]]


def test_rule_needs_every_condition():
    old = np.tile([700, 40, 300], (40, 1)); d1 = np.arange(40) < 15
    assert S.verdict(np.tile([850, 45, 150], (40, 1)), old, d1)["go_live"]
    assert not S.verdict(old + [5, 0, -5], old, d1)["go_live"]                        # tiny gain
    assert not S.verdict(np.tile([950, 200, 50], (40, 1)), old, d1)["rules"]["precision_kept"]
    worse = np.tile([900, 40, 100], (40, 1)); worse[d1] = [600, 40, 400]; assert not S.verdict(worse, old, d1)["go_live"]


def test_input_is_relative_to_the_river_and_shapes_hold():
    torch = pytest.importorskip("torch"); from teesta.ml import model as M
    x = M.inputs(np.array([[[100, 140], [0, 60]]], "uint8"), np.array([100])); assert x[0, 0].tolist() == [[0, 1], [0, -1]] and x[0, 1].tolist() == [[1, 1], [0, 1]]
    m = M.UNet(M.STUDENT); assert m(torch.zeros(2, 2, 64, 96)).shape == (2, 64, 96) and M.size(m) < 200_000


def test_live_input_equals_training_input():
    pytest.importorskip("torch"); from teesta.ml import model as M, test as T
    c = np.random.default_rng(0).integers(0, 256, (3, 16, 16)).astype("uint8"); b = np.array([90, 100.5, 110])
    assert np.allclose(M.inputs(c, b).numpy(), T.radar_input(c, b))


def test_test_tiles_use_each_place_once_and_only_test_data():
    from teesta.ml import label as L
    n = 60; y = np.zeros((n, 128, 128), "uint8"); y[:, :40] = 1; part = np.array(["test"] * 50 + ["train"] * 10)
    z = dict(part=part, y=y, section=np.arange(n) % 2, sat=np.array(["S1A", "S1D"])[np.arange(n) // 2 % 2], row=np.arange(n) // 2, col=np.zeros(n, int), s1=np.array(["2026-01-01"] * n))
    k = L.pick(z, 20); assert len(k) == 20 and max(k) < 50 and len({z["row"][i] for i in k}) == 20


def test_flooded_rice_fields_are_not_river():
    wet = np.array([1, 1, 1, 1, 0, 255], "uint8"); before = np.array([1, 0, 0, 255, 1, 0], "uint8"); near = np.array([1, 0, 1, 0, 1, 1], bool)
    assert D.remove_fields(wet, before, near).tolist() == [1, 0, 255, 255, 0, 255]


def test_repeated_images_of_one_place_do_not_shrink_the_interval():
    from teesta.ml import test as T
    r = np.random.default_rng(1); old = r.integers(50, 200, (12, 3)); new = old + r.integers(-20, 40, (12, 3)); p = np.arange(12)
    a, b = T.compare(new, old, p), T.compare(np.tile(new, (5, 1)), np.tile(old, (5, 1)), np.tile(p, 5))
    assert a["interval"] == b["interval"] and a["f1_gain"] == b["f1_gain"] and b["places"] == 12
