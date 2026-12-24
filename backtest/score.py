"""Compare the replay with the news list, following PLAN.md.   python backtest/score.py   (writes data/backtest.json)"""
import datetime as dt, json
from pathlib import Path

HERE = Path(__file__).parent; MARK = ("watch", "confirmed"); gap = lambda a, b: (dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days


def follow(entry, days):
    """When the site would have marked any of the entry's unions, seen from the loss and from the article."""
    on = lambda d: any(d["unions"][u]["state"] in MARK for u in entry["unions"]); share = lambda d: sum(v["state"] in MARK for v in d["unions"].values()) / len(d["unions"])
    loss, news = entry["lost_on"], entry["source"]["published"]; past = [d for d in days if d["date"] <= loss]; later = [d for d in days if d["date"] > loss]; first = None; already = bool(past) and on(past[-1])
    if already:
        for d in reversed(past):
            if not on(d): break
            first = d["date"]
    else: first = next((d["date"] for d in later if on(d)), None)
    then = [d for d in days if d["date"] <= news]; last = then[-1] if then else None
    kind = lambda d: next((d["unions"][u]["state"] for u in entry["unions"] if d["unions"][u]["state"] in MARK), next((d["unions"][u]["state"] for u in entry["unions"] if d["unions"][u]["state"] == "cannot_tell"), "no_change_seen"))
    return dict(place=entry["place"], unions=entry["unions"], lost_on=loss, published=news, outlet=entry["source"]["outlet"], url=entry["source"]["url"], what=entry["what"], found=first is not None, already_marked=already, first_marked=first,
                days_after_loss=gap(first, loss) if first else None, days_after_news=gap(first, news) if first else None, marked_on_news_day=bool(last and on(last)), state_on_news_day=kind(last) if last else None,
                chance=round(share(last), 2) if last else None, confirmed_at_end=any(days[-1]["unions"][u]["state"] == "confirmed" for u in entry["unions"]))


def main():
    rep, news = (json.loads((HERE / f).read_text(encoding="utf8")) for f in ("replay_2026.json", "news_2026.json")); days = rep["days"]
    rows, wide = ([follow(e, days) for e in news[k]] for k in ("unions", "upazilas")); named = {u for e in news["unions"] + news["upazilas"] for u in e["unions"]}; end = days[-1]["unions"]
    lost = lambda us, k: round(sum(end[u][k] for u in us if end[u]["state"] == "confirmed"), 1); others = [u for u in end if u not in named]; quiet = [u for u in others if end[u]["state"] == "confirmed"]
    backed = [u for u in quiet if end[u]["known_ha"] and end[u]["backed_ha"] >= .5 * end[u]["known_ha"]]
    w = [(v["backed_ha"], v["known_ha"]) for d in days for v in d["unions"].values() if v["state"] == "watch"]
    out = dict(season=2026, passes=len(days), first_pass=days[0]["date"], last_pass=days[-1]["date"], method="river-level-vv-2", reported=rows, reported_upazilas=wide,
               found=sum(r["found"] for r in rows), of=len(rows), marked_on_news_day=sum(r["marked_on_news_day"] for r in rows), expected_by_chance=round(sum(r["chance"] or 0 for r in rows), 1),
               marked_each_pass=[dict(date=d["date"], marked=sum(v["state"] in MARK for v in d["unions"].values()), cannot_tell=sum(v["state"] == "cannot_tell" for v in d["unions"].values())) for d in days],
               confirmed_unions=sum(v["state"] == "confirmed" for v in end.values()), unions=len(end), confirmed_without_news=len(quiet), of_these_backed_by_sentinel2=len(backed), not_backed=sorted(set(quiet) - set(backed)),
               watch_area_that_became_river=round(sum(a for a, _ in w) / max(.1, sum(b for _, b in w)), 3),
               confirmed_area_backed=round(lost(end, "backed_ha") / max(.1, lost(end, "known_ha")), 3), share_of_new_river_ever_marked=round(1 - sum(rep["never_marked_ha"].values()) / sum(rep["sentinel2_new_river_ha"].values()), 3))
    (HERE.parent / "data" / "backtest.json").write_text(json.dumps(out, indent=1), encoding="utf8")
    for r in rows + wide: print(r["place"][:30].ljust(31), "lost", r["lost_on"], "news", r["published"], "| first marked", r["first_marked"], "after loss", r["days_after_loss"], "after news", r["days_after_news"], "| on news day:", r["state_on_news_day"], "chance", r["chance"], "| confirmed at end", r["confirmed_at_end"])
    print(json.dumps({k: v for k, v in out.items() if k not in ("reported", "reported_upazilas", "marked_each_pass")}, indent=1)); print([(d["date"], d["marked"], d["cannot_tell"]) for d in out["marked_each_pass"]])


if __name__ == "__main__": main()
