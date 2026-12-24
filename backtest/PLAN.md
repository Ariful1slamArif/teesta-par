# Backtest plan, written before the replay of 2026

**Tuning uses 2024 and 2025 only.** Reference: automatic Sentinel-2 water (MNDWI), Nov-Dec, whole river. New river = land in every
clear Nov-Dec image of the year before, water in at least half of the clear ones this year, joined to the channel.

1. Water offset: 1.5 to 4.0 dB in steps of 0.5. Keep the one with the highest F0.5 of "confirmed" area, averaged over both years.
   F0.5 counts a false loss as worse than a missed one.
2. With that offset, "watch": flood limit 5, 10, 20, 30 or 50% of a union; 2 or 3 passes in a row; rough-river limit 40, 60 or 80%.
   Keep the highest F0.5, averaged over both years. A watch patch is right where Sentinel-2 shows new river the next Nov-Dec.
3. If the present setting is within 0.01 of the best, it stays.

**Replay of 2026.** For every pass from April, the pipeline sees only passes up to that day. A union counts as found if the site would
have shown "watch" or "confirmed" on or after the reported loss, or was already showing it. Reported: days between the first such image
and the loss, and between it and the article. The image date is used; the day it became downloadable is not known.

**Being fair to chance.** Marks elsewhere in a union also count as found, so the share of all 52 unions marked on the same day is
published beside the result. If most unions are marked, finding the reported ones means little.

**Marks with no news** are checked against Sentinel-2 in Nov-Dec 2026. No report found does not mean nothing happened.
The news list is in `news_2026.json`, frozen with this plan. Phase 1 already looked at Nov-Dec 2026 results while methods were compared,
so the confirmed figures for 2026 are not fully blind. The monsoon replay is.
