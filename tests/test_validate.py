"""Bad output must be refused, and must never replace good output."""
import json
import pytest
from teesta import build, validate

ZERO = dict(patches=0, area_ha=0, long_standing_ha=0, sandbar_ha=0, unknown_ground_ha=0, bank_retreat_ha=0, new_channel_ha=0, deepest_retreat_m=None)
ONE = ZERO | dict(patches=1, area_ha=2.0, long_standing_ha=2.0, bank_retreat_ha=2.0, deepest_retreat_m=50)


def good():
    p = dict(id="2026-1-1", union="test-a", season=2026, status="confirmed", kind="bank_retreat", ground="long_standing",
             area_ha=2.0, depth_m=50, under_water_since="2026-08-06")
    f = dict(type="Feature", geometry=dict(type="Polygon", coordinates=[[[89, 25], [89.01, 25], [89.01, 25.01], [89, 25]]]), properties=p)
    u = dict(id="test-a", name_en="A", name_bn="ক", upazila_en="B", upazila_bn="খ", district_en="C", district_bn="গ", center=[89, 25],
             bbox=[89, 25, 89.1, 25.1], state="confirmed", latest_image_usable=True, flooded_share=0.0, confirmed=ONE, watch=ZERO, buildings_nearby=None)
    season = lambda y, t: dict(season=y, images=[f"{y}-11-10", f"{y}-11-22"], satellites=["S1A"], river=t, unions={"test-a": t})
    return json.loads(json.dumps({"latest.json": dict(schema=1, generated_at="x", method="m", latest_image="2026-12-16", previous_image="2026-12-04", compared_image="2026-12-16", satellite="S1D",
                                track=114, season=2026, season_confirmed=True, image_problem=None, stale_after_days=15,
                                unions=dict(confirmed=1, watch=0, cannot_tell=0, no_change_seen=0), confirmed=ONE, watch=ZERO,
                                smallest_area_ha=.5, pixel_m=10, thresholds_db={"dry2026": -13.0}, source="s"),
            "unions.json": dict(schema=1, latest_image="2026-12-16", unions=[u]),
            "history.json": dict(schema=1, method="m", first_season=2023, seasons=[season(y, ONE) for y in (2023, 2024, 2025, 2026)]),
            "edges.geojson": dict(type="FeatureCollection", features=[dict(type="Feature", properties=dict(year=2026, images=["2026-11-10"]), geometry=dict(type="MultiLineString", coordinates=[[[89, 25], [89.1, 25.1]]]))]),
            "areas.geojson": dict(type="FeatureCollection", features=[f])}))   # no shared objects


def test_good_output_is_published(tmp_path):
    build.publish(good(), tmp_path / "out")
    assert validate.check(tmp_path / "out")["latest_image"] == "2026-12-16"


def _date(d): d["latest.json"]["latest_image"] = d["unions.json"]["latest_image"] = "2026-12-05"
def _huge(d):
    for x in (d["latest.json"]["confirmed"], d["unions.json"]["unions"][0]["confirmed"], d["areas.geojson"]["features"][0]["properties"]): x["area_ha"] = 900.0


BAD = {
    "unknown union": lambda d: d["areas.geojson"]["features"][0]["properties"].update(union="nowhere"),
    "flood not marked": lambda d: d["unions.json"]["unions"][0].update(flooded_share=0.4),
    "newest image not compared": lambda d: d["latest.json"].update(compared_image="2026-12-04"),
    "invented state": lambda d: d["unions.json"]["unions"][0].update(state="safe"),
    "totals do not match": lambda d: d["latest.json"]["confirmed"].update(area_ha=5.0),
    "failed threshold": lambda d: d["latest.json"]["thresholds_db"].update(dry2026=1.2),
    "missing Bangla name": lambda d: d["unions.json"]["unions"][0].update(name_bn=""),
    "depth on a new channel": lambda d: d["areas.geojson"]["features"][0]["properties"].update(kind="new_channel"),
    "impossible jump": _huge,
    "older than the live image": _date,
    "missing file": lambda d: d.pop("history.json"),
}


@pytest.mark.parametrize("name", BAD)
def test_bad_output_is_refused_and_live_data_kept(tmp_path, name):
    out = tmp_path / "out"; build.publish(good(), out); before = (out / "latest.json").read_text()
    d = good(); BAD[name](d)
    with pytest.raises(validate.BadOutput): build.publish(d, out)
    assert (out / "latest.json").read_text() == before
