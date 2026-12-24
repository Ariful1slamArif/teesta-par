"""Check output files before they can replace the live ones.

    python -m teesta.validate [folder]
"""
import json, sys
from pathlib import Path
from jsonschema import Draft202012Validator
from shapely.geometry import shape
from . import config as C


class BadOutput(ValueError):
    pass


def read(f):
    return json.loads(Path(f).read_text(encoding="utf8"))


def need(ok, message):
    if not ok: raise BadOutput(message)


def check(folder, previous=None):
    folder = Path(folder); d = {}
    files = {n: n.split(".")[0] for n in ("latest.json", "unions.json", "history.json", "areas.geojson", "edges.geojson")}
    files |= {f"areas/{f.name}": "areas" for f in sorted((folder / "areas").glob("*.geojson"))}
    for name, schema in files.items():
        need((folder / name).exists(), f"{name} is missing")
        d[name] = read(folder / name)
        e = next(iter(sorted(Draft202012Validator(read(C.SCHEMAS / f"{schema}.schema.json")).iter_errors(d[name]), key=lambda e: list(map(str, e.path)))), None)
        need(e is None, f"{name}: {e and e.message[:200]} at {e and list(e.path)}")
    latest, unions, history, areas = d["latest.json"], d["unions.json"]["unions"], d["history.json"]["seasons"], d["areas.geojson"]["features"]

    ids = {u["id"] for u in unions}
    need(len(ids) == len(unions), "duplicate union id")
    need(latest["latest_image"] == d["unions.json"]["latest_image"], "files disagree on the latest image")
    need(latest["previous_image"] < latest["latest_image"], "image dates are out of order")
    if latest["latest_image"][5:7] >= "04":
        need(latest["compared_image"] == latest["latest_image"], "new loss was not looked for in the newest image")
        need(all(u["latest_image_usable"] == (u["flooded_share"] <= C.FLOOD_SHARE and latest["image_problem"] is None) for u in unions), "a flooded union is not marked, or a clear one is")
    else: need(latest["compared_image"] < latest["latest_image"] and latest["watch"]["patches"] == 0, "new loss was looked for in the rice season")
    for s, n in latest["unions"].items(): need(n == sum(u["state"] == s for u in unions), f"count of {s} unions is wrong")
    for name in files:
        if not name.startswith("areas"): continue
        seen = set()
        for f in d[name]["features"]:
            p = f["properties"]
            need(p["union"] in ids, f"{name}: unknown union {p['union']}")
            need(p["id"] not in seen, f"{name}: repeated id {p['id']}"); seen.add(p["id"])
            need(shape(f["geometry"]).is_valid, f"{name}: broken shape {p['id']}")
            need((p["depth_m"] is None) == (p["kind"] == "new_channel"), f"{name}: depth given for a new channel")
    for status in ("confirmed", "watch"):
        total = sum(f["properties"]["area_ha"] for f in areas if f["properties"]["status"] == status)
        need(abs(total - latest[status]["area_ha"]) < 0.15, f"{status} areas do not add up")
        need(abs(total - sum(u[status]["area_ha"] for u in unions)) < 0.5, f"{status} union totals do not add up")
    if latest["unions"]["cannot_tell"] == 0 and latest["image_problem"] is None:
        need(all(u["latest_image_usable"] or u["state"] == "confirmed" for u in unions), "a flooded union is not marked")

    past = [s["river"]["area_ha"] for s in history if s["season"] != latest["season"]]
    if len(past) >= 3:
        need(latest["confirmed"]["area_ha"] + latest["watch"]["area_ha"] <= 3 * max(past), "impossible jump: over 3 times the worst past year")
    if previous and (Path(previous) / "latest.json").exists():
        old = read(Path(previous) / "latest.json"); need(old["latest_image"] <= latest["latest_image"], "newest image is older than the one already live")
        before = {s["season"]: s for s in read(Path(previous) / "history.json")["seasons"]}; now = {s["season"]: s for s in history}
        if old["method"] == latest["method"]:
            need(before.keys() <= now.keys(), "a finished season disappeared")
            for y in before:        # the same images must give the same loss
                a, b = before[y], now[y]; need(a["images"] != b["images"] or abs(a["river"]["area_ha"] - b["river"]["area_ha"]) <= max(1, .01 * a["river"]["area_ha"]), f"loss in {y} changed although its images did not")
    return latest


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else C.OUT
    try: r = check(folder)
    except BadOutput as e: sys.exit(f"INVALID: {e}")
    print("valid; latest image", r["latest_image"])
