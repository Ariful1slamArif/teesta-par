"""The API must say the same as the site's own files, with the date and the notice on every answer."""
import json
import pytest
from fastapi.testclient import TestClient
from api.main import app
from teesta import config as C

api = TestClient(app)
read = lambda f: json.loads((C.OUT / f).read_text(encoding="utf8"))
UNIONS, LATEST = read("unions.json")["unions"], read("latest.json")


@pytest.mark.parametrize("path", ["/unions", f"/unions/{UNIONS[0]['id']}", f"/unions/{UNIONS[0]['id']}/areas", "/seasons"])
def test_every_answer_has_the_date_and_the_notice(path):
    d = api.get(path).json()
    assert d["latest_image"] == LATEST["latest_image"] and "not an official warning" in d["notice"]["en"] and "সরকারি সতর্কবার্তা নয়" in d["notice"]["bn"]


def test_unions_match_the_file():
    d = api.get("/unions").json(); assert d["count"] == len(UNIONS)
    for state, n in LATEST["unions"].items(): assert api.get("/unions", params={"state": state}).json()["count"] == n
    assert {u["id"]: u["confirmed_loss_ha"] for u in d["unions"]} == {u["id"]: u["confirmed"]["area_ha"] for u in UNIONS}


def test_upazila_in_both_languages():
    u = UNIONS[0]; a, b = (api.get("/unions", params={"upazila": u[k]}).json()["count"] for k in ("upazila_en", "upazila_bn"))
    assert a == b == sum(x["upazila_en"] == u["upazila_en"] for x in UNIONS)


def test_areas_and_years_add_up():
    s = read("history.json")["seasons"]; got = api.get("/seasons").json()["seasons"]
    assert [x["loss_ha"] for x in got] == [x["river"]["area_ha"] for x in s]
    u = next(iter(s[-1]["unions"])); assert api.get(f"/unions/{u}").json()["loss_by_year_ha"][str(s[-1]["season"])] == s[-1]["unions"][u]["area_ha"]
    assert all(f["properties"]["union"] == u for f in api.get(f"/unions/{u}/areas").json()["features"])


def test_wrong_input_is_refused():
    assert api.get("/unions/nowhere").status_code == api.get("/unions/nowhere/areas").status_code == 404
    assert api.get("/unions", params={"state": "safe"}).status_code == 422 and api.post("/unions").status_code == 405


def test_accuracy_shows_the_misses():
    d = api.get("/accuracy").json(); assert d["against_sentinel2"]["share_of_new_river_found"] < 1 and d["against_news"]["not_backed"]


def test_health_and_docs(): assert api.get("/health").json()["ok"] and api.get("/").status_code == 200 and "/unions" in api.get("/openapi.json").json()["paths"]
