# Phase 0 result: GO, with limits (24 Dec 2026)

Rule: at least 3 of 8 reported areas with a lasting-loss patch 30 m deep or more, deeper than
twice the worst false loss, and at least half of the area's loss also seen by Sentinel-2.
At least 5 unmoved noise cells are required.

| Area | Lasting loss (ha) | Seen by both satellites (ha) | Deepest patch seen by both (m) | Sentinel-2 agrees | 2nd radar track agrees | First seen in Sept (ha) | Original rule | Revised rule |
|---|---|---|---|---|---|---|---|---|
| Kapasia | 68.5 | 56.7 | 177 | 83% | 74% | 11.6 | pass | pass |
| Tepa Kharibari (Char Kharibari) | 53.1 | 43.9 | 240 | 83% | not covered | 14.9 | **fail** | pass |
| Khuniagachh | 54.7 | 42.9 | 193 | 78% | 90% | 2.6 | pass | pass |
| Ulipur (4 unions) | 87.2 | 57.9 | 240 | 66% | 92% | 6.5 | pass | pass |
| Rajarhat (3 unions) | 65.8 | 42.1 | 251 | 64% | 94% | 5.1 | pass | pass |
| Gangachara (5 unions) | 253.4 | 194.8 | 1098 (new channel, not bank retreat) | 77% | 83% | 39.5 | pass | pass |
| Kaunia (2 unions) | 35.6 | 29.5 | 206 | 83% | 96% | 4.6 | pass | pass |
| Pirgachha (2 unions) | 2.9 | 0.0 | 0 | 0% | 93% | 0.1 | **fail** | **fail** |

Numbers are from the revised rule (`results/vv`). The original rule is in `results/sum`.
"First seen in Sept" = land on 30 Aug, water on 23 Sep and 5 Oct.

**Noise:** 13 one-km cells where Sentinel-2 shows the edge moved 5 m or less. False lasting loss: 0 in all 13.
The raw radar water edge wobbled by a median of 6 m and a worst case of 61 m between the two years.
Four cells are on the Teesta and nine on the Jamuna, because almost nothing on the Teesta stayed still.
Patches under 0.5 ha are discarded, so smaller false patches would not show in this figure.

## What changed after the first look at results
1. The first run printed NO-GO: 6 areas passed but only 4 noise cells qualified and 5 are required.
   Three off-Teesta stretches were added. The cell-picking rule was not changed. The original rule then gave GO (6 areas).
2. The original radar rule (VV+VH) mistook dry sand for water. In VH they are only 1-1.5 dB apart; in VV, 6 dB or more.
   A VV-only rule was added and gives 7 areas. It was chosen after seeing these images, so its numbers are not an independent test.
3. An Otsu divide-by-zero bug was fixed. It affected only the first VV run.

## Limits
- "Loss" includes sandbars. Only 4-8% of it in Gangachara and Khuniagachh was green in Nov-Dec 2025, against 57-62% in Kaunia and Kapasia.
  It is not a measure of farmland or homes lost.
- "Depth" is distance from the old channel edge. A new channel through a sandbar scores high without any bank retreating.
- Only about 14% of the loss (85 of 621 ha) can be dated to September. Most was already under water by 30 August, as flood or as earlier erosion.
  This does not confirm the 386-house week itself.
- Kapasia is at the confluence, and most of its loss is along the Brahmaputra-Jamuna, not the Teesta.
- Water looks about 1-1.5 dB darker in the 2026 Sentinel-1D images than in the 2025 Sentinel-1A ones. Thresholds must be set per period.
- Only 1 radar pass per 12 days on each of two tracks since July 2026.

Data: Sentinel-1 RTC and Sentinel-2 L2A (Copernicus, via Microsoft Planetary Computer). Unions: geoBoundaries / BBS / OCHA, CC BY 3.0 IGO.

**Added in Phase 1:** both Phase 0 rules used Otsu, which was later found to count much bare sand as water.
The GO still stands, because the "seen by both satellites" columns do not depend on it, but use the Phase 1 numbers, not these radar areas.
