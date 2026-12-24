"""Build config/unions.geojson and config/corridor.geojson. Run once; outputs are committed.

Inputs in data/cache: unions_bbox.geojson (geoBoundaries ADM4 + upazila names), names/*.json
(nuhil/bangladesh-geocode, MIT) and low.npz (share of Nov-Dec images 2017-2026 with VV < -15 dB, 80 m).
"""
import difflib, json, re
import geopandas as gpd, numpy as np
from rasterio.features import shapes
from rasterio.transform import from_origin
from shapely.geometry import LineString, shape
from .config import CACHE, CONFIG, CRS

# Rough path read off the 80 m footprint map; it only selects which water is the Teesta.
PATH = [(684500, 2919000), (687500, 2914000), (692000, 2911000), (697000, 2901000), (706500, 2897000),
        (710500, 2888000), (711500, 2877000), (716000, 2870000), (725500, 2863000), (735000, 2863000),
        (744500, 2855000), (752000, 2848000), (755000, 2838000), (761000, 2828500), (768500, 2824500)]


def plain(s):
    s = re.sub(r"[^a-z]", "", s.lower())
    for a, b in (("ee", "i"), ("sh", "s"), ("ch", "c"), ("hh", "h"), ("v", "b")): s = s.replace(a, b)
    return s


def closest(name, rows):
    score = lambda r: difflib.SequenceMatcher(None, plain(r["name"]), plain(name)).ratio()
    r = max(rows, key=score); return r, score(r)


def table(name):
    d = json.loads((CACHE / "names" / f"{name}.json").read_text(encoding="utf8"))
    return next(x["data"] for x in d if x.get("type") == "table")


def main():
    CONFIG.mkdir(exist_ok=True)
    z = np.load(CACHE / "low.npz")
    t = from_origin(float(z["x0"]), float(z["y1"]), 80, 80)
    wet = (z["occ"] > 0.05).astype("uint8")
    river = gpd.GeoSeries([shape(g) for g, v in shapes(wet, wet == 1, transform=t)], crs=CRS)
    river = river[river.area > 100_000].intersection(LineString(PATH).buffer(4500, cap_style="flat"))
    u = gpd.read_file(CACHE / "unions_bbox.geojson").to_crs(CRS)
    country = u.buffer(150).union_all().buffer(-150)
    corridor = river.union_all().buffer(1500).buffer(500).buffer(-500).intersection(country)
    corridor = max(getattr(corridor, "geoms", [corridor]), key=lambda g: g.area)

    u["km2"] = u.intersection(corridor).area / 1e6
    u = u[(u.km2 > 0.5)].copy()
    D, U, N = table("districts"), table("upazilas"), table("unions")
    rows, weak = [], []
    for r in u.itertuples():
        d, _ = closest(r.district, D)
        p, _ = closest(r.upazila, [x for x in U if x["district_id"] == d["id"]])
        if "paurashava" in r.shapeName.lower():
            name, bn, q = f"{r.upazila} Paurashava", p["bn_name"] + " পৌরসভা", 1
        else:
            n, q = closest(r.shapeName, [x for x in N if x["upazilla_id"] == p["id"]])
            name, bn = r.shapeName, n["bn_name"]
            if q < 0.75: weak.append((r.shapeName, n["name"], bn, round(q, 2)))
        slug = lambda s: re.sub(r"[^a-z]+", "-", s.lower()).strip("-")
        rows.append(dict(id=f"{slug(r.upazila)}-{slug(name)}", name_en=name, name_bn=bn, upazila_en=r.upazila,
                         upazila_bn=p["bn_name"], district_en=r.district, district_bn=d["bn_name"], geometry=r.geometry))
    g = gpd.GeoDataFrame(rows, crs=CRS)
    assert g.id.is_unique, g.id[g.id.duplicated()].tolist()
    g["geometry"] = g.simplify(15)
    g.sort_values("id").to_crs(4326).to_file(CONFIG / "unions.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)
    gpd.GeoDataFrame(geometry=[corridor.simplify(40)], crs=CRS).to_crs(4326).to_file(
        CONFIG / "corridor.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)
    print(len(g), "unions; corridor", round(corridor.area / 1e6), "km2; name matches to check by eye:", weak)


if __name__ == "__main__":
    main()
