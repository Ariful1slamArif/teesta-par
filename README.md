# Teesta Par (তিস্তা পাড়)

**Live site: https://ariful1slamarif.github.io/teesta-par/**

Every monsoon the Teesta river in northern Bangladesh takes farmland and homes. This free, Bangla-first site shows where, union by union, from Sentinel-1 satellite radar. It is a student project and a monitor, not an official warning.

## What works today

- 52 unions, monsoons 2018 to 2026, latest image 16 December 2026
- A simple method: river water is dark to radar, and land that is still river after the flood has gone is counted as lost
- Search in Bangla or English, before/after drawings, a map with a year slider, share pictures, offline use

## How well it does

Checked against Sentinel-2 optical images for 2026:

| | |
|---|---|
| Erosion patches where Sentinel-2 shows river now | 329 of 329 |
| ... and also land there a year before | 282 of 329 (86%) |
| Unions in the news that were confirmed after the monsoon | 11 of 11, but so were 37 of all 52 |
| Area marked in the monsoon that became river | 18% |
| Share of the river's new area that is found | about 54% |
| Known miss | houses reported lost in Pirgachha, September 2026 |

Losses under 0.5 ha are not shown. Nothing has been checked on the ground. Building counts are estimates from maps made before the erosion. More in [docs/PHASE1.md](docs/PHASE1.md).

**Trained model: not live.** A small U-Net finds more water in a single radar image than the simple method (F1 0.86 against 0.71 on 1,511 test tiles). Those tiles were labelled automatically from Sentinel-2 and not checked by hand, and on Sentinel-1D, the satellite in use now, the model marks more false water (precision 0.90 against 0.95). So the simple method stays. Details in [docs/PHASE3.md](docs/PHASE3.md).

**Replay of 2026.** Run image by image with only what was known each day, the site had a mark in 9 of 11 unions on the day the news reported losses. That is close to the 7.5 expected by chance, because up to 41 of 52 unions were marked at once. A monsoon mark is weak evidence, so the site calls it "Under water: flood or erosion". Details in [docs/PHASE4.md](docs/PHASE4.md).

**Updates.** A job on GitHub looks for a new satellite image every day. If anything fails, the last good data stays and an issue is opened. See [docs/UPDATES.md](docs/UPDATES.md).

Not done yet: test tiles corrected by hand.

## Run it

```
pip install -r requirements.txt -r requirements-dev.txt
python -m teesta.build          # radar images to data/out (first run downloads a lot)
cd site && npm ci && npx playwright install chromium
npm run build && npm run preview
```

Tests: `python -m pytest`, and `npm test` inside `site/`.

## Data credits

- Contains modified Copernicus Sentinel data 2017-2026, through Microsoft Planetary Computer
- Union boundaries: BBS and OCHA, through geoBoundaries (CC BY 3.0 IGO). Bangla names: Nuhil Mehdy
- Roads and water: © OpenStreetMap contributors (ODbL), through Protomaps
- Buildings: Overture Maps Foundation (ODbL), including OpenStreetMap, Google Open Buildings and Microsoft
- Fonts: Anek Bangla and Hind Siliguri (SIL Open Font License)

Code is under the [MIT licence](LICENSE). The data keeps its own licences.
