"""A small read-only API over the same files the site uses. For developers; the site does not need it.

    fastapi run api/main.py        then open http://localhost:8000/docs
"""
import json, os
from enum import Enum
from pathlib import Path
from typing import Annotated, Any
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("TEESTA_DATA", ROOT / "data"))
TEXT = {l: json.loads((ROOT / "site" / "src" / "text" / f"{l}.json").read_text(encoding="utf8")) for l in ("bn", "en")}

app = FastAPI(title="Teesta Par", version="1.0.0", description="Where the Teesta river in Bangladesh has taken land, by union, from Sentinel-1 radar. " + TEXT["en"]["notOfficial"])


class State(str, Enum):
    confirmed = "confirmed"; watch = "watch"; cannot_tell = "cannot_tell"; no_change_seen = "no_change_seen"


class Words(BaseModel):
    en: str; bn: str


class Dated(BaseModel):
    """Every answer carries the image date and says that this is not an official warning."""
    latest_image: str
    compared_image: str
    notice: Words


class Union(BaseModel):
    id: str; name: Words; upazila: Words; district: Words
    center: tuple[float, float]
    state: State
    state_means: Words
    confirmed_loss_ha: float


class UnionPage(Dated):
    union: Union
    loss_by_year_ha: dict[int, float]


class Unions(Dated):
    count: int
    unions: list[Union]


class Season(BaseModel):
    season: int; images: list[str]; loss_ha: float; older_land_ha: float; sandbar_ha: float; unions_with_loss: int


class Seasons(Dated):
    seasons: list[Season]


class Health(BaseModel):
    ok: bool; latest_image: str


def read(name: str) -> Any:
    """Read on every request: the files are small, and a new image is picked up without a restart."""
    return json.loads((DATA / name).read_text(encoding="utf8"))


def both(f) -> Words: return Words(en=f("en"), bn=f("bn"))


def dated() -> dict:
    d = read("out/latest.json")
    return dict(latest_image=d["latest_image"], compared_image=d["compared_image"], notice=both(lambda l: TEXT[l]["notOfficial"]))


def union(u: dict) -> Union:
    return Union(id=u["id"], **{k: both(lambda l: u[f"{k}_{l}"]) for k in ("name", "upazila", "district")}, center=u["center"], state=u["state"],
                 state_means=both(lambda l: TEXT[l]["states"][u["state"]]), confirmed_loss_ha=u["confirmed"]["area_ha"])


def find(id: str) -> dict:
    u = next((u for u in read("out/unions.json")["unions"] if u["id"] == id), None)
    if u is None: raise HTTPException(404, "No such union. See /unions for the list.")
    return u


@app.get("/", include_in_schema=False)
def home(): return RedirectResponse("/docs")


@app.get("/health")
def health() -> Health: return Health(ok=True, latest_image=read("out/latest.json")["latest_image"])


@app.get("/unions")
def unions(state: State | None = None, upazila: Annotated[str | None, Query(description="English or Bangla name", max_length=60)] = None) -> Unions:
    """All unions along the river. `watch` means under water in the last two images: flood or erosion, not proof of loss."""
    rows = [union(u) for u in read("out/unions.json")["unions"]]
    if state: rows = [u for u in rows if u.state == state]
    if upazila: rows = [u for u in rows if upazila.strip().casefold() in (u.upazila.en.casefold(), u.upazila.bn)]
    return Unions(**dated(), count=len(rows), unions=rows)


@app.get("/unions/{id}")
def one_union(id: str) -> UnionPage:
    """One union, with its confirmed loss in every finished monsoon."""
    u = find(id)
    return UnionPage(**dated(), union=union(u), loss_by_year_ha={s["season"]: s["unions"].get(id, {}).get("area_ha", 0) for s in read("out/history.json")["seasons"]})


@app.get("/unions/{id}/areas")
def areas(id: str) -> dict[str, Any]:
    """GeoJSON outlines from the current season. Look at `status`: only `confirmed` is land lost."""
    find(id); d = dated()
    return {"type": "FeatureCollection", **d, "features": [f for f in read("out/areas.geojson")["features"] if f["properties"]["union"] == id]}


@app.get("/seasons")
def seasons() -> Seasons:
    """Confirmed loss along the whole river, one row for each finished monsoon."""
    return Seasons(**dated(), seasons=[Season(season=s["season"], images=s["images"], loss_ha=s["river"]["area_ha"], older_land_ha=s["river"]["long_standing_ha"],
                                              sandbar_ha=s["river"]["sandbar_ha"], unions_with_loss=len(s["unions"])) for s in read("out/history.json")["seasons"]])


@app.get("/accuracy")
def accuracy() -> dict[str, Any]:
    """How the results compare with Sentinel-2 and with the news, misses included."""
    return {"against_sentinel2": read("accuracy.json"), "against_news": read("backtest.json")}
