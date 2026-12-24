"""Shared settings for the Phase 0 feasibility test. Fixed BEFORE looking at results."""
from pathlib import Path
import geopandas as gpd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
CRS = "EPSG:32645"
RES = 10

# Places named in the UNB / Ittefaq report of 16 Sep 2026, mapped to unions.
# Where only an upazila was named, its Teesta-side unions are used.
AREAS = {
    "Kapasia": ("Sundarganj", ["Kapasia"]),
    "Tepa Kharibari": ("Dimla", ["Tepa Kharibari"]),  # Char Kharibari
    "Khuniagachh": ("Lalmonirhat Sadar", ["Khuniagachh"]),  # printed "Khuliagachh"
    "Ulipur": ("Ulipur", ["Bazra", "Thetroy", "Daldalia", "Gunaigachh"]),
    "Rajarhat": ("Rajarhat", ["Bidyananda", "Gharialdanga", "Nazimkhan"]),
    "Gangachara": ("Gangachara", ["Kolkanda", "Lakshmitari", "Nohali", "Marania", "Gajaghanta"]),
    "Kaunia": ("Kaunia", ["Kaunia Bala Para", "Tepa Madhupur"]),
    "Pirgachha": ("Pirgachha", ["Chhaola", "Tambulpur"]),
}

# Radar dates, by role. Orbit 114 (ascending) is the main track; 150 (descending)
# is an independent repeat of the same-season comparison.
S1 = {
    114: {
        "dry25": ["2025-02-05", "2025-02-17", "2025-03-13"],
        "nd25": ["2025-11-08", "2025-11-20", "2025-12-02", "2025-12-14"],
        "dry26": ["2026-01-31", "2026-02-12", "2026-02-24"],
        "event": ["2026-07-13", "2026-08-06", "2026-08-18", "2026-08-30",
                  "2026-09-11", "2026-09-23", "2026-10-05", "2026-10-17"],
        "nd26": ["2026-11-10", "2026-11-22", "2026-12-04", "2026-12-16"],
    },
    150: {
        "nd25": ["2025-11-10", "2025-11-22", "2025-12-04", "2025-12-16"],
        "nd26": ["2026-11-12", "2026-11-24", "2026-12-06", "2026-12-18"],
    },
}
S2 = {"nd25": ("2025-11-10", "2025-12-20"), "nd26": ("2026-11-10", "2026-12-20")}


# Extra stretches used only to measure noise (lon/lat boxes, off the Teesta). Added after
# the first run found just 4 unmoved cells; the rule that picks cells was not changed.
CONTROLS = {
    "ctl Dharla": (89.60, 25.77, 89.70, 25.87),
    "ctl Sariakandi": (89.55, 24.85, 89.65, 24.95),
    "ctl Sirajganj": (89.68, 24.40, 89.78, 24.50),
}


def control_boxes():
    from shapely.geometry import box
    out = {}
    for k, b in CONTROLS.items():
        q = gpd.GeoSeries([box(*b)], crs=4326).to_crs(CRS).total_bounds
        out[k] = tuple(int(round(v / 100) * 100) for v in q)
    return out


def areas():
    u = gpd.read_file(CACHE / "unions_bbox.geojson").to_crs(CRS)
    out = {}
    for name, (upz, unions) in AREAS.items():
        g = u[(u.upazila == upz) & u.shapeName.isin(unions)]
        assert len(g) == len(unions), (name, sorted(g.shapeName))
        out[name] = g.union_all()
    return out


def boxes(buffer=1000):
    out = {}
    for name, geom in areas().items():
        x0, y0, x1, y1 = geom.buffer(buffer).bounds
        out[name] = tuple(int(f(v / 100) * 100) for f, v in
                          zip((__import__("math").floor,) * 2 + (__import__("math").ceil,) * 2,
                              (x0, y0, x1, y1)))
    return out
