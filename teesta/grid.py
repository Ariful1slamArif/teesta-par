"""The river grid: a 10 m raster of the corridor, stored as one value per corridor pixel."""
from functools import cache
import geopandas as gpd, numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from .config import CONFIG, CRS, RES


@cache
def corridor():
    return gpd.read_file(CONFIG / "corridor.geojson").to_crs(CRS).geometry.iloc[0]


@cache
def unions():
    return gpd.read_file(CONFIG / "unions.geojson").to_crs(CRS)


@cache
def frame():
    """(transform, height, width) covering the corridor, snapped to 100 m."""
    x0, y0, x1, y1 = corridor().bounds
    x0, y0, x1, y1 = np.floor(x0 / 100) * 100, np.floor(y0 / 100) * 100, np.ceil(x1 / 100) * 100, np.ceil(y1 / 100) * 100
    return from_origin(x0, y1, RES, RES), int((y1 - y0) / RES), int((x1 - x0) / RES)


@cache
def mask():
    t, h, w = frame()
    return rasterize([corridor()], (h, w), transform=t, dtype="uint8").astype(bool)


@cache
def union_ids():
    """uint8 raster: 1 + row number in unions(), 0 outside."""
    t, h, w = frame()
    return rasterize([(g, i + 1) for i, g in enumerate(unions().geometry)], (h, w), transform=t, dtype="uint8")
