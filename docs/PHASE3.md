# Phase 3: a small model against the simple method

Status: trained and tested against automatic labels only. **The simple method stays live**, because the test tiles were not
corrected by hand and the go-live rule asks for that.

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
| Test | 2, 5 | from Nov 2025 | 1,511, of which 44 are set aside for correction by hand (not done) |

Half of the 44 test tiles are Sentinel-1D, which is not in training or validation.

**Rule for going live.** Written before training, in `teesta/ml/score.py`: F1 at least 0.03 better, 95% interval above 0,
not worse on Sentinel-1D, precision at most 0.02 lower.

**Known limits.**
- The simple method's offset was fitted on Nov-Dec 2025 images, which are in the test period. This favours the simple method.
- Labels are 20 m sharp (the SWIR band), so narrow channels are uncertain.
- Test tiles all hold some water (4% to 85%), so they say little about false water far from the river.
- Hand corrections, when made, start from the automatic label, which may pull them towards it.

## Training (Colab T4, 40 epochs, one run)

Scores on the 462 validation tiles, which also chose the epoch and the cut-off.

| | Precision | Recall | F1 | Weights |
|---|---|---|---|---|
| Simple method | 0.866 | 0.682 | 0.763 | none |
| Teacher | 0.866 | 0.847 | 0.856 | 1,926,721 |
| Student alone | 0.870 | 0.838 | 0.854 | 121,105 |
| Student with teacher | 0.873 | 0.840 | 0.856 | 121,105 |

Distillation gained 0.002 in one run. That is no evidence that it helps.

## Test against automatic labels

`python -m teesta.ml.test --automatic`, full numbers in `data/model_test_automatic.json`. Places and seasons the model never saw.
The reference is MNDWI from Sentinel-2, **not checked by hand**. Intervals resample 128 places.

| Test tiles | Simple P / R / F1 | Model P / R / F1 | F1 gain (95% interval) |
|---|---|---|---|
| All 1,511 | 0.764 / 0.659 / 0.708 | 0.874 / 0.853 / 0.863 | 0.156 (0.141 to 0.172) |
| The 44 set aside | 0.834 / 0.658 / 0.736 | 0.894 / 0.847 / 0.870 | 0.135 (0.104 to 0.173) |
| Sentinel-1D, 376 | 0.946 / 0.627 / 0.754 | 0.899 / 0.866 / 0.882 | 0.128 (0.116 to 0.143) |
| Nov-Dec, 871 | 0.934 / 0.655 / 0.770 | 0.903 / 0.872 / 0.887 | 0.117 (0.107 to 0.128) |
| Jan-Mar, 640 | 0.484 / 0.671 / 0.563 | 0.785 / 0.790 / 0.787 | 0.225 (0.193 to 0.259) |

What to be careful about:
- **More false water where it matters.** On Sentinel-1D and in Nov-Dec, the images that confirm erosion, the model's precision is
  lower (0.899 against 0.946, and 0.903 against 0.934). False water can become false erosion.
- **One image, not several.** This compares single passes. The live site takes the median of up to four passes, which removes speckle
  and helps the simple method. Before any switch, both must be compared the way the site uses them.
- The model learned from the same kind of label it is scored on here, so shared mistakes do not show.

To finish the test: correct the tiles, `label take FILE`, then `python -m teesta.ml.test`. Nothing may be tuned on the numbers above.
