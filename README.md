# Teesta Par (তিস্তা পাড়)

[![Site](https://github.com/Ariful1slamArif/teesta-par/actions/workflows/site.yml/badge.svg)](https://github.com/Ariful1slamArif/teesta-par/actions/workflows/site.yml) [![Daily update](https://github.com/Ariful1slamArif/teesta-par/actions/workflows/update.yml/badge.svg)](https://github.com/Ariful1slamArif/teesta-par/actions/workflows/update.yml) [![API](https://github.com/Ariful1slamArif/teesta-par/actions/workflows/api.yml/badge.svg)](https://github.com/Ariful1slamArif/teesta-par/actions/workflows/api.yml)

**Live site: https://ariful1slamarif.github.io/teesta-par/** ([English](https://ariful1slamarif.github.io/teesta-par/en/))

[![The home page in Bangla, with the river's edges drawn as stitches](docs/site.png)](https://ariful1slamarif.github.io/teesta-par/)

## The problem

Every monsoon the Teesta river in northern Bangladesh takes farmland and homes.
Families near the bank have no simple way to see where it is happening, village by village.
This free, Bangla-first site shows it for 52 unions, from satellite radar that sees through cloud.

It is a student project and a monitor, not an official warning.

## How it works

```mermaid
flowchart LR
  A["Sentinel-1 radar<br/>one image every 12 days"] --> B["Find the river<br/>water is dark to radar"]
  B --> C{"Was it land in the<br/>last two dry seasons?"}
  C -- "yes, monsoon image" --> D["Under water:<br/>flood or erosion"]
  C -- "yes, Nov-Dec image" --> E["Confirmed erosion"]
  D --> F["Checks"]
  E --> F
  F -- pass --> G["Website and API"]
  F -- fail --> H["Keep the last good data,<br/>open an issue"]
```

A job on GitHub looks for a new image every day and publishes it without help ([docs/UPDATES.md](docs/UPDATES.md)). The site is plain files, about 150 KB for the first visit, and pages you have opened also work offline.

## Results, misses included

Results for 2026, compared with Sentinel-2 optical images and with news reports:

| Question | Result |
|---|---|
| Is the river there now, in the erosion patches we show? | 329 of 329 |
| Was there also land a year before? | 282 of 329 (86%) |
| How much of the river's new area is found? | about 54% |
| Were the unions in the news confirmed after the monsoon? | 11 of 11, but so were 37 of all 52 |
| Were they marked on the day of the news? | 9 of 11, with about 7.5 expected by chance |
| How much of the area marked in the monsoon became river? | 18% |
| Known miss | houses reported lost in Pirgachha, September 2026 |

So after the water goes down, what the site shows is mostly right, but almost half of the new river is missed. During the monsoon the marks are weak evidence. That is why the site then says "Under water: flood or erosion" and nothing stronger. Method and full tables: [docs/PHASE4.md](docs/PHASE4.md).

**A trained model that is not used.** A small U-Net finds more water in a single radar image than the simple method (F1 0.86 against 0.71 on 1,511 test tiles). Its labels were made automatically from Sentinel-2 and not checked by hand, and on Sentinel-1D, the satellite in use now, it marks more false water (precision 0.90 against 0.95). So the simple method stays live. Details: [docs/PHASE3.md](docs/PHASE3.md).

## Limits

- Losses under 0.5 ha are not shown. One house falling into the river may not appear.
- Nobody has checked the results on the ground.
- During the monsoon, flood and erosion look the same.
- From January to March wet rice fields look like water, so new loss is not looked for.
- Building counts are estimates from maps made before the erosion.

## Run it

You need Python 3.13 and Node 22 or newer.

```
pip install -r requirements.txt -r requirements-dev.txt
cd site && npm ci && npx playwright install chromium
npm run build && npm run preview     # the site, from the data in this repository
```

- Look for new images and rebuild the data: `python -m teesta.update` (the first run downloads about 80 images)
- Tests: `python -m pytest`, and `npm test` inside `site/`
- API for developers: `docker compose up`, then open http://localhost:8000/docs. The site does not need it.

## Data credits

- Contains modified Copernicus Sentinel data 2017-2026, through Microsoft Planetary Computer
- Union boundaries: BBS and OCHA, through geoBoundaries (CC BY 3.0 IGO). Bangla names: Nuhil Mehdy
- Roads and water: © OpenStreetMap contributors (ODbL), through Protomaps
- Buildings: Overture Maps Foundation (ODbL), including OpenStreetMap, Google Open Buildings and Microsoft
- Fonts: Anek Bangla and Hind Siliguri (SIL Open Font License)

To cite this project, use [CITATION.cff](CITATION.cff). Code is under the [MIT licence](LICENSE). The data keeps its own licences.

## বাংলায়

তিস্তা পাড় একটি বিনা মূল্যের ওয়েবসাইট। তিস্তা নদী কোন ইউনিয়নে জমি ভেঙে নিচ্ছে, স্যাটেলাইটের ছবি থেকে তা এখানে দেখা যায়। নতুন ছবি এলে সাইট নিজে থেকেই হালনাগাদ হয়।

- বর্ষার পানি নামার পর যা দেখানো হয়, তার বেশির ভাগই মেলে। বর্ষার মধ্যে বন্যা ও ভাঙন আলাদা করা যায় না।
- প্রায় ৪ বিঘার চেয়ে ছোট ভাঙন দেখা যায় না। নদীর নতুন অংশের প্রায় ৫৪ শতাংশ ধরা পড়ে।
- এটি একটি ছাত্র প্রকল্প, সরকারি সতর্কবার্তা নয়। পানি উন্নয়ন বোর্ড ও স্থানীয় প্রশাসনের কথা মেনে চলুন।
- কোনো তথ্য ভুল মনে হলে [এখানে জানান](https://github.com/Ariful1slamArif/teesta-par/issues/new?template=mistake.yml)।
