import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "backtest"))
import score


def day(d, **s): return dict(date=d, unions={u: dict(state=x) for u, x in s.items()})


def entry(lost, news): return dict(unions=["a"], place="p", lost_on=lost, what="", source=dict(outlet="o", url="u", published=news))


def test_a_mark_that_was_already_there_counts_from_its_start():
    d = [day("2026-07-01", a="no_change_seen", b="watch"), day("2026-07-13", a="watch", b="watch"), day("2026-07-25", a="watch", b="watch"), day("2026-08-06", a="watch", b="watch")]
    r = score.follow(entry("2026-07-26", "2026-07-30"), d); assert (r["first_marked"], r["days_after_loss"], r["days_after_news"], r["chance"]) == ("2026-07-13", -13, -17, 1.0) and r["already_marked"]


def test_late_and_missed_places():
    d = [day("2026-07-01", a="watch"), day("2026-07-13", a="cannot_tell"), day("2026-07-25", a="confirmed")]
    r = score.follow(entry("2026-07-14", "2026-07-15"), d); assert r["found"] and not r["marked_on_news_day"] and r["state_on_news_day"] == "cannot_tell" and r["days_after_news"] == 10
    d[-1] = day("2026-07-25", a="no_change_seen"); assert not score.follow(entry("2026-07-14", "2026-07-15"), d)["found"]


def test_published_result_matches_the_replay_and_the_news_list():
    b = json.loads((ROOT / "data" / "backtest.json").read_text()); n = json.loads((ROOT / "backtest" / "news_2026.json").read_text()); days = json.loads((ROOT / "backtest" / "replay_2026.json").read_text())["days"]
    assert b["reported"] == [score.follow(e, days) for e in n["unions"]] and b["of"] == len(n["unions"])
