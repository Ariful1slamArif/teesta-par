# Phase 4: replay of 2026 (25 Dec 2026)

Plan, news list and rules were committed before the replay (`backtest/PLAN.md`, commit f5b73cc).

**In short.** After the monsoon the result is good. During the monsoon it says little.

## Tuning on 2024 and 2025
| Water offset (dB) | 1.5 | 2.0 | 2.5 (live) | 3.0 | 3.5 | 4.0 |
|---|---|---|---|---|---|---|
| Mean F0.5 | 0.603 | 0.643 | 0.660 | 0.666 | 0.655 | fails |

Best "watch" setting 0.359, present one 0.354. Both gaps are under the 0.01 set in the plan, so nothing changed.
Only 30-35% of the "watch" area became river in 2024 and 2025 (18% in 2026). None of the 30 settings tried did much better.

## Reported places
Days are from the satellite image to the event; minus means the mark was there first. "Marked by chance" = share of all 52 unions marked that day.

| Place | Loss | News | Marked since | Days after loss | Days after news | State on news day | Marked by chance |
|---|---|---|---|---|---|---|---|
| Palashpur | 2026-05-02 | [2026-05-02](https://bangladeshpost.net/posts/kurigram-residents-face-fresh-displacement-as-teesta-devours-land-169080) | 2026-05-07 | +5 | +5 | no change seen | 48% |
| Ramhari | 2026-06-19 | [2026-06-26](https://www.protifolon.com/all-bangladesh/news/118549/) | 2026-04-25 | -55 | -62 | cannot tell | 40% |
| Bhorer Pakhi | 2026-07-16 | [2026-09-05](https://www.ajkerpatrika.com/bangladesh/gaibandha/ajpje3pgnx1uv) | 2026-08-30 | +45 | -6 | watch | 79% |
| Kacharipara | 2026-07-18 | [2026-07-21](https://www.dailyamardesh.com/bangladesh/rangpur/amddj6jj984hx) | 2026-07-01 | -17 | -20 | watch | 63% |
| Hokdanga | 2026-09-02 | [2026-09-09](https://www.deshrupantor.com/719033/) | 2026-08-18 | -15 | -22 | watch | 79% |
| Char Kharibari | 2026-09-09 | [2026-09-16](https://en.ittefaq.com.bd/18135/several-hundred-families-homeless-in-teesta) | 2026-08-18 | -22 | -29 | watch | 77% |
| Khuniagachh union | 2026-09-09 | [2026-09-16](https://en.ittefaq.com.bd/18135/several-hundred-families-homeless-in-teesta) | 2026-08-18 | -22 | -29 | watch | 77% |
| Joyram Ojha, Challishsal char | 2026-09-15 | [2026-09-19](https://djugeralo.com/tista-river/) | 2026-08-18 | -28 | -32 | watch | 77% |
| South Daldalia and Hindupara | 2026-09-30 | [2026-10-03](https://hindus-news.com/post/5370/) | 2026-08-18 | -43 | -46 | watch | 63% |
| Dauabari | 2026-10-15 | [2026-10-22](https://www.rupalibangladesh.com/ajkerpatrika/news/174848) | 2026-10-17 | +2 | -5 | watch | 75% |
| Madhuram | 2026-12-11 | [2026-12-18](https://samakal.com/whole-country/article/388933/) | 2026-08-18 | -115 | -122 | confirmed | 71% |
| Kaunia upazila | 2026-09-09 | [2026-09-16](https://en.ittefaq.com.bd/18135/several-hundred-families-homeless-in-teesta) | 2026-05-07 | -125 | -132 | watch | 77% |
| Pirgachha upazila | 2026-09-09 | [2026-09-16](https://en.ittefaq.com.bd/18135/several-hundred-families-homeless-in-teesta) | 2026-05-07 | -125 | -132 | watch | 77% |

- Marked on the day of the news: 9 of 11 unions. Expected by chance: 7.5. This does not show skill.
- Confirmed after the monsoon: 11 of 11, against 37 of all 52. Picking 11 unions at random would do that about 1 time in 70.
- The last two rows name only an upazila and are not in these counts. Pirgachha was marked in the monsoon but not confirmed.
- A minus is not a prediction. Marks in April and May are the normal rise of the river.

## Published patches against Sentinel-2, whole river
| Patches | All | River there now | and land a year before | and land in every clear image a year before |
|---|---|---|---|---|
| all | 329 | 329 | 282 | 197 |
| reported unions | 142 | 142 | 118 | 84 |
| other unions | 187 | 187 | 164 | 113 |
| over 2 ha | 173 | 173 | 165 | 125 |
| under 2 ha | 156 | 156 | 117 | 72 |
| older land | 179 | 179 | 159 | 117 |
| sandbar | 150 | 150 | 123 | 80 |

This replaces the 231 of 237 from Phase 1, which covered only the reported areas and compared with a median image.
Confirmed patches cover 54% of the new river that Sentinel-2 shows.

## Erosion with no news
24 confirmed unions had no report that we found. At least half of the confirmed area agrees with the strict Sentinel-2 reading in 20 of them.
Not in: chilmari-chilmari, rajarhat-gharialdanga, sundarganj-chandipur, ulipur-gunaigachh.

## Limits
- News and marks are matched by union. The mark may be far from the village.
- Some loss dates are the start of a period in the article ("past seven days"). For Madhuram a week before the article is assumed.
- News found by searching in December 2026. Some pages could not be opened. Absence of news is not absence of loss.
- Sentinel-2 water is automatic (MNDWI), not checked by hand. Nobody went to the field.
- When each image became downloadable is not known, so real delays would be longer.
- Phase 1 had already looked at Nov-Dec 2026, so the confirmed figures are not fully blind.

Run: `backtest/tune.py`, `backtest/replay.py` (about 10 minutes), `backtest/score.py`, `backtest/check_confirmed.py`.
