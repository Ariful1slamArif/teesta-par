# Phase 1: pipeline and simple baseline (24 Dec 2026)

**Data source.** Sentinel-1 RTC (VV, track 114) from Microsoft Planetary Computer. It needs no account or key and costs nothing.
Earth Engine is not used yet.

**Rule** (`river-level-vv-2`). Stable land = land in the last two dry seasons and last year's Nov-Dec.
Confirmed = stable land that is joined to the river in the Nov-Dec images, at least 0.5 ha.
Watch = the same in the last two passes before that. Cannot tell = over 20% of a union's stable land under water, or a wind-roughened river.

## Checked against Sentinel-2 (reported areas only, Nov-Dec 2026)
| | Two-group Otsu (first try) | River-level cut (now) |
|---|---|---|
| Cut | -12.8 dB | -17.9 dB |
| Radar water that is water | 53% | 93% |
| Water that radar finds | 97% | 82% |

- (Replaced by a whole-river check in PHASE4.md.) 231 of 237 confirmed patches (97.5%) are at least half confirmed by Sentinel-2 as land a year ago and water now.
- Radar patches cover 51% of the new river Sentinel-2 sees. Part of this is by design (land that was water in a recent dry season is left out); the split is not measured.
- The offset was fitted on 2025 only. The 2026 figures were visible while methods were being compared, so this is not a blind test. Phase 4 is.
- Seasons before 2025 are not checked against Sentinel-2.

## Known limits
- Dry-season cuts vary from -12.6 to -16.4 dB and are not checked against Sentinel-2. A cut that is too high hides change. One that is too low can call wet ground land, but the Nov-Dec image must also show land.
- "Long-standing" means land in every image of the previous 3 years. It does not mean farmed, built on or lived on.
- 2018 and 2019 cannot be split into sandbar and long-standing land (record too short). Dry 2017 has 2 images and Nov-Dec 2023 has 3.
- "Under water since" is the first pass after which a patch stays under water. During high water that is flood, not proof of the erosion date.
- Kapasia is covered only near the confluence, not along the Jamuna.
- No change is seen in the two riverside unions of Pirgachha, where the news reported houses lost.
- `buildings_nearby` counts mapped buildings within 200 m of confirmed loss and outside the river (Overture Maps, December 2026). Nobody has checked these counts on the ground.
- Flood (20%) and rough-water (60%) limits are first guesses, to be tuned on 2024-2025 in Phase 4.
- A full rebuild takes about 8 minutes on the owner's PC with images already downloaded.
