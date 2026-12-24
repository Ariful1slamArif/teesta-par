"""The daily job must keep good data when something goes wrong."""
import datetime as dt
import pytest, requests
from teesta import build, config as C, passes, update
from test_validate import good


@pytest.fixture
def live(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "OUT", tmp_path / "out"); build.publish(good(), C.OUT)
    return {p.name: p.read_bytes() for p in C.OUT.glob("*json")}


def same(live): return {p.name: p.read_bytes() for p in C.OUT.glob("*json")} == live
def cat(*days, coverage=1.0): return {d: dict(satellite="S1D", frames=[], coverage=coverage) for d in days}


def test_nothing_new_changes_nothing(live, monkeypatch, tmp_path):
    monkeypatch.setattr(passes, "saved_catalogue", lambda *a: cat("2026-12-04", "2026-12-16")); monkeypatch.setattr(build, "run", lambda *a: pytest.fail("rebuilt"))
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "o")); update.main("2026-12-20")
    assert same(live) and (tmp_path / "o").read_text().split() == ["changed=false", "image=2026-12-16", "age=4", "old=false"]


@pytest.mark.parametrize("today,old", [("2026-12-31", "old=false"), ("2027-01-01", "old=true")])
def test_old_data_is_reported(live, monkeypatch, tmp_path, today, old):
    monkeypatch.setattr(passes, "saved_catalogue", lambda *a: cat("2026-12-16")); monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "o")); update.main(today)
    assert old in (tmp_path / "o").read_text()


def test_a_half_published_pass_waits():
    assert update.newest(cat("2026-12-16") | cat("2026-12-28", coverage=.6), "2026-12-30") == "2026-12-16"


def test_a_shrunken_catalogue_is_an_error(live, monkeypatch):
    monkeypatch.setattr(passes, "saved_catalogue", lambda *a: cat("2026-12-04"))
    with pytest.raises(RuntimeError): update.main("2026-12-20")
    assert same(live)


def test_an_impossible_result_keeps_the_good_data(live, monkeypatch):
    monkeypatch.setattr(passes, "saved_catalogue", lambda *a: cat("2026-12-28"))
    def bad(today, out):
        d = good(); d["latest.json"]["confirmed"]["area_ha"] = 9999.0; build.publish(d, C.OUT)
    monkeypatch.setattr(build, "run", bad)
    with pytest.raises(ValueError): update.main("2026-12-29")
    assert same(live)


def test_a_rebuild_without_the_new_image_is_an_error(live, monkeypatch):
    monkeypatch.setattr(passes, "saved_catalogue", lambda *a: cat("2026-12-28")); monkeypatch.setattr(build, "run", lambda *a: None)
    with pytest.raises(RuntimeError): update.main("2026-12-29")
    assert same(live)


def test_a_finished_year_may_not_change(live):
    d = good(); past = next(s for s in d["history.json"]["seasons"] if s["season"] == 2024); past["river"]["area_ha"] = 9.0
    with pytest.raises(ValueError, match="2024"): build.publish(d, C.OUT)
    assert same(live)


def test_no_internet_is_an_error_not_an_empty_list(monkeypatch):
    def down(*a, **k): raise requests.ConnectionError("no network")
    monkeypatch.setattr(requests, "post", down); monkeypatch.setattr(passes.time, "sleep", lambda s: None)
    with pytest.raises(requests.ConnectionError): passes.catalogue("2026-12-01", "2026-12-20")
