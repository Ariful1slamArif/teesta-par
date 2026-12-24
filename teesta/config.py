"""Fixed choices for the simple baseline. Phase 4 tunes these on 2024-2025 only."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
PASSES = CACHE / "passes"
CONFIG = ROOT / "config"
SCHEMAS = ROOT / "schemas"
OUT = ROOT / "data" / "out"

METHOD = "otsu-vv-1"
CRS = "EPSG:32645"
RES = 10                     # metres
ORBIT = 114                  # ascending track that covers the whole river every year since 2017
FIRST_YEAR = 2017            # first year of the record; first season with a full baseline is 2018

# (first day, last day, most passes used), as month-day
DRY = ("01-20", "03-15", 3)  # low river
POST = ("11-05", "12-31", 4) # after the level has dropped
MONSOON = ("06-15", "11-04", 40)

MIN_COVERAGE = 0.98          # share of the river a pass must cover to be used
MIN_PATCH_PX = 50            # 0.5 ha
CHANNEL_PX = 1000            # 10 ha of joined water counts as river channel
TOUCH_PX = 3                 # a patch this close to the old channel is bank retreat
OLD_LAND_MIN_YEARS = 3       # needs this much record before calling land long-standing
FLOOD_SHARE = 0.20           # more stable land than this under water: cannot tell
ROUGH_SHARE = 0.60           # less river visible than this: wind-roughened, cannot tell
STALE_DAYS = 15
