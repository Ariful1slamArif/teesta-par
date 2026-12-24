# Automatic updates

`.github/workflows/update.yml` runs once a day, at about 09:23 Bangladesh time. GitHub may start it late.

1. It asks Planetary Computer for the list of Sentinel-1 passes on our track.
2. No new pass that covers the whole river: it stops. This is normal on most days, because the satellite comes every 12 days.
3. New pass: it downloads that pass, rebuilds the results and checks them (`teesta/validate.py`).
4. Checks pass: it commits `data/out` under the repository owner's name and starts the Site workflow, which tests and publishes the site.
5. Anything fails: nothing is committed, the site keeps its last good data, and an issue is opened. The next day it tries again.

## What counts as an impossible result
- a file is missing or has the wrong form, or totals do not add up
- the newest image is older than the one already live
- the loss is over 3 times the worst past year
- the loss of a finished year changes although its images did not

## Issues it can open
| Issue | What to do |
|---|---|
| The daily update failed | Open the log in the issue. If it was the internet or Planetary Computer, it fixes itself the next day. |
| No new satellite image | The newest image is over 15 days old and the site says so. Wait, unless it lasts for weeks. |
| The site could not be published | The data is saved but not live. Open the log, then run the Site workflow again. |

An open issue is not repeated. Close it when the problem is solved.

## If the updates stop
GitHub switches off scheduled workflows in a public repository after 60 days without activity.
New data is committed about every 12 days, so this should only happen if updates have been failing for a long time.

To switch it on again: open the repository on GitHub, then **Actions**, **Daily update**, **Enable workflow**. Or run:

    gh workflow enable update.yml -R Ariful1slamArif/teesta-par

To start it by hand: **Actions**, **Daily update**, **Run workflow**. Tick "Rebuild" to rebuild without a new image.

## January to March
Wet rice fields look like water to the radar. In these months new images are still added, but new loss is not looked for, and "no change seen" keeps the date of the last December image.

## Speed
Downloaded passes, water masks and finished years are kept in the GitHub Actions cache. If the cache is lost, everything is downloaded and calculated again.
