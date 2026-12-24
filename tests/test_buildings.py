import numpy as np
from teesta import buildings as B


def test_counts_only_dry_buildings_close_to_the_change():
    change = np.zeros((2500, 60), bool); change[995:1005, 30] = True     # crosses a band edge
    river = np.zeros_like(change); river[1000, 31] = True
    ids = np.ones(change.shape, int); ids[1005:] = 2
    rc = np.array([1000, 1000, 1000, 1024, 1026, 10]), np.array([31, 40, 55, 30, 30, 30])
    #              in river, 100 m, 250 m, 200 m (union 2), 220 m, far
    assert B.near(change, river, ids, 2, rc).tolist() == [0, 1, 1]


def test_no_change_means_no_buildings():
    z = np.zeros((10, 10), bool); assert B.near(z, z, z.astype(int), 1, (np.array([1]), np.array([1]))).sum() == 0
