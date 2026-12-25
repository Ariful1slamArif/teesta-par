# Teesta Par (তিস্তা পাড়)

Free, Bangla-first static site showing where the Teesta is eating into land, from Sentinel-1 radar.
First user: a family near the river, on a cheap phone with slow internet. When needs conflict, they win.

**Current phase: 6 (release).** Design approved by Ariful on 24 Dec 2026. Site public at https://ariful1slamarif.github.io/teesta-par/.

## Rules that never bend
- No fake data: no invented sites, counts, accuracy, users or quotes. Missing data gets an honest empty state. Synthetic data only inside tests.
- A monitor, not a warning system. Never write "safe", "no danger" or "নিরাপদ" about a place. Say "No change seen in the image of [date]" in both languages.
- Every page shows the latest image date and: student project, not an official warning; follow the Water Development Board and local authorities.
- Free only. Ask before adding anything that needs a card or could bill.
- Secrets never go in code, logs, commits or the browser.
- Look up current official docs before using Earth Engine, GitHub Pages, Actions or any library.
- Report failures plainly, with the number.
- Flood is not erosion: "confirmed" needs water after the level drops, or in the next dry season.

## Git
- Ariful is the only author. No co-author line, no "Generated with" line, no session link in commits or PRs.
- Two GitHub accounts are logged in on this PC. This repo belongs to `Ariful1slamArif`; check `git config user.name` and `user.email` in this repo before the first commit.
- Read `git log` before every push. Small commits. Never force-push. Do not commit the build prompt.
- The public repo is created in Phase 2, only after the home page design is approved.

## STOP points
1. End of Phase 0: show pictures, table, GO/NO-GO.
2. Phase 2: show the home page at 360 px and 1280 px before creating the repo.
3. Before pushing any change to the profile README.

## Commands
- `python -m teesta.build` finds new passes, downloads, rebuilds and validates `data/out` (`--offline` skips the network, `--today YYYY-MM-DD` replays a date)
- `python -m teesta.validate` checks `data/out`; bad output never replaces good output
- `python checks/against_sentinel2.py` compares with Sentinel-2 (needs the Phase 0 cache)
- `python -m pytest`
- `python -m teesta.regions` rebuilds `config/` (rarely needed)
- `pip install -r requirements.txt -r requirements-dev.txt`
- Windows: keep the virtual environment in a short path, or pip fails on the 260-character limit

Website, from `site/` (run the pipeline first, the site reads `data/out`):
- `npm ci`, `npm run build` (also draws the share pictures with a browser), `npm run preview`; `npm test` needs a build first
- Pushing to `main` runs `.github/workflows/site.yml`: tests, then deploy
- `node tools/shots.mjs` takes screenshots at 360 and 1280 px (`MOTION=1` for the opening animation)
- `python tools/fonts.py` rebuilds the fonts. Never drop "unused" glyphs: it breaks Bangla conjuncts.
- All text is in `site/src/text/bn.json` and `en.json`. Astro stays on 6: version 7 needs a newer Node than this PC has.
- `npm run check` (astro check) crashes in the language server; not solved yet.

- `python -m teesta.basemap YYYYMMDD` and `python -m teesta.buildings RELEASE` refresh the base map and building points (rarely needed)
- Never stitch the border of our study area as a river edge: use `openEdge()` in `site/src/lib/data.ts`.
- Contacts are in `data/contacts.json`. Only 999 and 333 were confirmed on official pages; 1090 was not.
- Waiting for Ariful: public email for "Report a mistake", and whether 1 bigha = 33 decimals is right locally.

Water model (Phase 3), `pip install -r requirements-ml.txt`:
- `python -m teesta.ml.data` builds the tiles; `python -m teesta.ml.label make` writes the correction page; `label take FILE` stores Ariful's corrections
- `python -m teesta.ml.pack` makes the zip for `notebooks/train_water_model.ipynb` (this PC has no GPU); put the returned files in `data/cache/ml/models/`
- `python -m teesta.ml.test` compares with the simple method. The go-live rule is in `teesta/ml/score.py`, fixed before training: do not change it after seeing results. Never tune on test tiles.
- Status: model trained (`data/model/`), tested against automatic labels only (`--automatic`), NOT live. Ariful chose on 24 Dec 2026 not to correct the tiles by hand. Never call these labels hand-corrected. Before any switch, compare on multi-pass medians, as the site uses.

## Facts checked (24 Dec 2026)
- Phase 0 reads Sentinel-1 RTC and Sentinel-2 L2A from Microsoft Planetary Computer, which needs no account. Earth Engine is not set up yet.
- At 89.55E 25.62N, every catalogued pass since July 2026 is Sentinel-1D: one per 12 days on each of tracks 114 and 150. No 1C pass found there.
- "Khuliagachh" in the article is Khuniagachh, Lalmonirhat Sadar. Char Kharibari is in Tepa Kharibari union, Dimla.
- HDX boundaries stop at upazila and have no Bangla names. Unions come from geoBoundaries ADM4 (BBS/OCHA, CC BY 3.0 IGO, 2020). A source for Bangla names is still needed.

## Phase 0 outcome
GO, approved. Details and limits: `phase0/REPORT.md`. Carry into Phase 1:
- Use VV for water; dry sand looks like water in VH.
- Set thresholds per period; Sentinel-1D water is about 1-1.5 dB darker than 1A.
- Separate sandbar change from loss of farmed or built land, and new channels from bank retreat.
- Compare the same season (Nov-Dec with Nov-Dec), not February with December.

## Phase 1 outcome
Results and limits: `docs/PHASE1.md`. The pipeline reads Planetary Computer, not Earth Engine.
Do not go back to plain Otsu: this river has three groups (water, sand, plants) and Otsu counts sand as water.

## Phase 4 outcome
Results and limits: `docs/PHASE4.md`. Tuning kept every setting. "Watch" marks most unions in the monsoon and is close to chance: never present it as detection or prediction.
Public accuracy numbers come from `data/accuracy.json` and `data/backtest.json`; do not go back to 231 of 237. 2026 is no longer blind: any new "watch" rule must be tuned on 2024-2025 and tested on 2027.

## Phase 5 outcome
`.github/workflows/update.yml` runs `python -m teesta.update` daily, commits `data/out` and starts `site.yml`. Guide: `docs/UPDATES.md`.
- The site must work in every season. To test another one: `TEESTA_OUT=cache/junk/out-2026-07-13 npm run build` (a folder under `data/`, made with `build.run("2026-07-13", folder, download=False)`), then `npx playwright test` with the same variable.
- From April to mid November there is no final result for the current year: the site shows last year (`shown`) plus "Under water: flood or erosion" (state name in the data: `watch`).
- January to March: rice fields look like water, so new loss is not looked for (`compared_image` stays in December).
- Finished years are cached in `data/cache/years`. Change `METHOD` in `config.py` whenever the method changes, or old results are reused.

## Phase 6
- `api/` is a read-only FastAPI over `data/`, run with `docker compose up` (tested in `.github/workflows/api.yml`; Docker is not on this PC). The site must never depend on it.
- For a release, update the version in `CITATION.cff` and `api/main.py` together.
