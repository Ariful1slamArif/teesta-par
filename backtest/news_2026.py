"""Writes backtest/news_2026.json: Teesta erosion reported in 2026, each article read on 24-25 Dec 2026.

Frozen before the replay was run. Only losses count, not places called "at risk". One entry per union: the first
dated report. lost_on is the first day of loss the article gives. Articles that could not be opened, were from
another year, or had no date were left out. Three more reports of the same unions are kept under "later".
"""
import json
from pathlib import Path

A = lambda t, u, d: dict(outlet=t, url=u, published=d)
UNB = A("Ittefaq / UNB", "https://en.ittefaq.com.bd/18135/several-hundred-families-homeless-in-teesta", "2026-09-16")
AMAN = A("Rupali Bangladesh", "https://www.rupalibangladesh.com/ajkerpatrika/news/174848", "2026-10-22")
E = lambda unions, place, lost_on, what, src, later=(): dict(unions=unions, place=place, lost_on=lost_on, what=what, source=src, later=list(later))
UNIONS = [
    E(["rajarhat-nazimkhan"], "Palashpur", "2026-05-02", "land and homesteads, no count", A("Bangladesh Post / UNB", "https://bangladeshpost.net/posts/kurigram-residents-face-fresh-displacement-as-teesta-devours-land-169080", "2026-05-02")),
    E(["rajarhat-bidyananda"], "Ramhari", "2026-06-19", "at least 25 homesteads in a week", A("Protifolon", "https://www.protifolon.com/all-bangladesh/news/118549/", "2026-06-26"),
      [dict(place="Char Bidyananda and Taiyab Khan", lost_on="2026-07-15", what="20 houses in 2 days", source=A("Daily Karatoa", "https://www.dailykaratoa.com/article-print/176603", "2026-07-17"))]),
    E(["sundarganj-kapasia"], "Bhorer Pakhi", "2026-07-16", "about 100 families, then 83 more in early September", A("Ajker Patrika", "https://www.ajkerpatrika.com/bangladesh/gaibandha/ajpje3pgnx1uv", "2026-09-05"),
      [dict(place="Bhorer Pakhi and Singijani", lost_on="2026-09-02", what="83 families in 72 hours", source=A("BSS", "https://www.bssnews.net/district/421042", "2026-09-04"))]),
    E(["gangachara-nohali"], "Kacharipara", "2026-07-18", "at least 8 homesteads in a few days", A("Amar Desh", "https://www.dailyamardesh.com/bangladesh/rangpur/amddj6jj984hx", "2026-07-21")),
    E(["ulipur-thetroy"], "Hokdanga", "2026-09-02", "about 8 acres and part of a homestead in a week", A("Desh Rupantor", "https://www.deshrupantor.com/719033/", "2026-09-09")),
    E(["dimla-tepa-kharibari"], "Char Kharibari", "2026-09-09", "families displaced, no house count", UNB),
    E(["lalmonirhat-sadar-khuniagachh"], "Khuniagachh union", "2026-09-09", "erosion almost daily, no count", UNB),
    E(["gangachara-lakshmitari"], "Joyram Ojha, Challishsal char", "2026-09-15", "1 house, then 18 to 27 homes in a week of October", A("Juger Alo", "https://djugeralo.com/tista-river/", "2026-09-19"),
      [dict(place="Challishsal char", lost_on="2026-10-14", what="18 or 27 homes (reports differ), 50 acres", source=AMAN)]),
    E(["ulipur-daldalia"], "South Daldalia and Hindupara", "2026-09-30", "at least 20 houses, 50 acres", A("Hindus News", "https://hindus-news.com/post/5370/", "2026-10-03")),
    E(["hatibandha-daoabari"], "Dauabari", "2026-10-15", "homes and farmland, no separate count", AMAN),
    E(["lalmonirhat-sadar-rajpur"], "Madhuram", "2026-12-11", "at least 3 homes; day of loss not given, a week before publication is assumed", A("Samakal", "https://samakal.com/whole-country/article/388933/", "2026-12-18")),
]
# Only the upazila is named: found if any of its Teesta-side unions is marked. Counted apart from the unions above.
UPAZILAS = [E(["kaunia-kaunia-bala-para", "kaunia-tepa-madhupur"], "Kaunia upazila", "2026-09-09", "part of 53 houses in three upazilas", UNB),
            E(["pirgachha-chhaola", "pirgachha-tambulpur"], "Pirgachha upazila", "2026-09-09", "part of 53 houses in three upazilas", UNB)]

if __name__ == "__main__":
    f = Path(__file__).with_name("news_2026.json"); known = {x["properties"]["id"] for x in json.loads((f.parents[1] / "config" / "unions.geojson").read_text(encoding="utf8"))["features"]}
    assert all(u in known for e in UNIONS + UPAZILAS for u in e["unions"]); f.write_text(json.dumps(dict(unions=UNIONS, upazilas=UPAZILAS), indent=1), encoding="utf8"); print(len(UNIONS), len(UPAZILAS))
