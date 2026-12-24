# Phase 3: a small model against the simple method

Status: data, code and trial run ready. Not trained fully, not tested. The simple method is live.

**Data.** 78 Sentinel-1 passes with a clear Sentinel-2 image at most 3 days away, 2017 to 2026. Two passes were
dropped (no clear Nov-Dec image the year before). Label: MNDWI > 0, with clouds and their shadows unknown.

**Rice fields.** From January to March, irrigated fields hold water and MNDWI counts them as water: on 14 Feb 2021 this
made 24.8% of the area "water". Water that was land in the previous Nov-Dec is now land, or unknown within 300 m of the
channel. That day's share fell to 6.5%.

**Split.** No river section and no season is shared between parts.

| Part | River sections | Images | Tiles (1.28 km) |
|---|---|---|---|
| Train | 1, 3, 6 | to March 2024 | 9,452 |
| Validation | 4 | Nov 2024 to March 2025 | 462 |
| Test | 2, 5 | from Nov 2025 | 1,511, of which 44 are corrected by hand |

Half of the 44 test tiles are Sentinel-1D, which is not in training or validation.

**Rule for going live.** Written before training, in `teesta/ml/score.py`: F1 at least 0.03 better, 95% interval above 0,
not worse on Sentinel-1D, precision at most 0.02 lower.

**Known limits.**
- The simple method's offset was fitted on Nov-Dec 2025 images, which are in the test period. This favours the simple method.
- Labels are 20 m sharp (the SWIR band), so narrow channels are uncertain.
- Test tiles all hold some water (4% to 85%), so they say little about false water far from the river.
- The hand corrections start from the automatic label, which may pull them towards it.
