"""Turn radar passes into the site's data files."""
import argparse, datetime as dt, hashlib, json, shutil
import geopandas as gpd, numpy as np
from rasterio.features import geometry_mask, shapes
from rasterio.windows import from_bounds
from shapely.geometry import mapping, shape
from . import buildings, change as X, config as C, edges, grid, passes as P, validate


def full(vec, dtype=None):
    m = grid.mask(); a = np.zeros(m.shape, dtype or vec.dtype); a[m] = vec
    return a


class River:
    """Water masks per season, kept packed so ten years fit in memory."""
    def __init__(self, cat):
        self.cat, self.w, self.used, self.threshold, self.unreadable = cat, {}, {}, {}, set()

    def _add(self, key, dates, core=None):
        f = C.CACHE / "water" / f"{C.METHOD}_{key}_{len(dates)}_{dates[-1]}{'_core' if core and len(dates) == 1 else ''}.npz"
        if not f.exists():
            q = P.load(dates[0]) if len(dates) == 1 else X.combine([P.load(d) for d in dates])
            w, v, t = X.water(full(q), grid.mask(), self.get(core) if core else None); m = grid.mask()
            f.parent.mkdir(parents=True, exist_ok=True)
            np.savez(f, w=np.packbits(w[m]), v=np.packbits(v[m]), t=t)
        z = np.load(f); self.w[key] = z["w"], z["v"]
        self.used[key], self.threshold[key] = dates, round((int(z["t"]) - 1) / 8 - 30, 2)

    def season(self, kind, year):
        key = f"{kind}{year}"
        if key not in self.w:
            d = [x for x in P.choose(self.cat, year, dict(dry=C.DRY, post=C.POST)[kind]) if P.path(x).exists()]
            if len(d) < 2: return None
            # dry-season images: take the river level where the river was already known to be
            core = None if kind == "post" else self.season("post", max(year - 1, C.FIRST_YEAR))
            self._add(key, d, core)
        return key

    def single(self, date):
        """One pass. If the river cannot be found in it (strong wind), the mask is empty and `unreadable` holds the date.

        From January to March wet rice fields confuse the search for the river, so it starts from the last known river.
        """
        if date not in self.w:
            core = self.season("post", season_of(date)) if date[5:7] < "04" else None
            try: self._add(date, [date], core)
            except ValueError as e:
                print(date, "cannot be read:", e, flush=True); n = (int(grid.mask().sum()) + 7) // 8; self.w[date] = (np.zeros(n, "uint8"),) * 2; self.used[date] = [date]; self.unreadable.add(date)
        return date

    def get(self, key, part=0):
        m = grid.mask(); return full(np.unpackbits(self.w[key][part], count=int(m.sum())).astype(bool))


def season_of(date):
    y, m = int(date[:4]), int(date[5:7])
    return y if m >= 4 else y - 1


def baseline(r, year):
    """(stable land, old channel, valid) for the monsoon of `year`, or None if the record is too short."""
    k = [r.season("dry", year - 1), r.season("dry", year), r.season("post", year - 1)]
    if None in k: return None
    m = grid.mask(); valid = m.copy()
    for x in k: valid &= r.get(x, 1)
    a, b, c = (r.get(x) for x in k)
    return X.stable_land(a, b, c, valid), X.channel(b | c, m), valid


def recent_water(r, year):
    """Water at any time in the LAND_YEARS before this monsoon, or None if the record is too short.

    The window is the same length for every year. "Never water since 2017" would get stricter
    each year and make loss of older land look as if it were falling.
    """
    if year - C.LAND_YEARS < C.FIRST_YEAR: return None
    out = np.zeros(grid.mask().shape, bool)
    for y in range(year - C.LAND_YEARS, year + 1):
        for kind in ("dry", "post") if y < year else ("dry",):
            k = r.season(kind, y)
            if k: out |= r.get(k)
    return out


def patches(change, old, year, status, young):
    """Polygons with union, size, kind and ground type."""
    t, h, w = grid.frame(); U, ids = grid.unions(), grid.union_ids(); out = []
    dist = X.distance(old, grid.mask())
    for g, _ in shapes(change.astype("uint8"), change, connectivity=8, transform=t):
        p = shape(g); n = round(p.area / C.RES ** 2)
        if n < C.MIN_PATCH_PX: continue
        win = from_bounds(*p.bounds, t).round_offsets().round_lengths(); k = win.toslices()
        inside = ~geometry_mask([p], (int(win.height), int(win.width)), from_bounds_transform(win, t))
        u = np.bincount(ids[k][inside], minlength=len(U) + 1); u[0] = 0
        if not u.any(): continue
        d = dist[k][inside]; row = U.iloc[int(u.argmax()) - 1]
        kind = "bank_retreat" if d.min() <= C.TOUCH_PX * C.RES else "new_channel"
        ground = "unknown" if young is None else "sandbar" if young[k][inside].mean() >= .5 else "long_standing"
        c = p.representative_point()
        out.append(dict(geometry=p, id=f"{year}-{int(c.x // 10)}-{int(c.y // 10)}", union=row.id, season=year, status=status,
                        kind=kind, ground=ground, area_ha=round(n / 100, 1),
                        depth_m=int(round(np.percentile(d, 95), -1)) if kind == "bank_retreat" else None))
    return out


def from_bounds_transform(win, t):
    from rasterio.windows import transform
    return transform(win, t)


def year_patches(r, y, post, keep):
    """Confirmed patches of one season. Finished seasons are remembered, since their images no longer change."""
    kinds = [r.season(k, q) for q in range(max(C.FIRST_YEAR, y - C.LAND_YEARS), y + 1) for k in ("dry", "post")]
    rules = [C.METHOD, C.WATER_OFFSET_DB, C.MIN_PATCH_PX, C.CHANNEL_PX, C.TOUCH_PX, C.LAND_YEARS, C.FIRST_YEAR, [r.used[k] for k in kinds if k], (C.CONFIG / "unions.geojson").read_text(encoding="utf8")]
    f = C.CACHE / "years" / f"{y}_{hashlib.sha256(json.dumps(rules).encode()).hexdigest()[:16]}.json"
    if keep and f.exists(): return [p | {"geometry": shape(p["geometry"])} for p in json.loads(f.read_text())]
    b = baseline(r, y); rows = patches(X.confirmed(b[0] & r.get(post, 1), r.get(post), grid.mask()), b[1], y, "confirmed", recent_water(r, y))
    if keep: f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps([p | {"geometry": mapping(p["geometry"])} for p in rows]))
    return rows


def geojson(rows):
    if not rows: return {"type": "FeatureCollection", "features": []}
    g = gpd.GeoDataFrame(rows, crs=C.CRS); g["geometry"] = g.simplify(8).buffer(0); g = g.to_crs(4326)
    r = lambda c: [r(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 5), round(c[1], 5)]
    f = []
    for geom, p in zip(g.geometry, rows):
        m = mapping(geom); q = {k: v for k, v in p.items() if k != "geometry"}
        f.append({"type": "Feature", "geometry": {"type": m["type"], "coordinates": r(m["coordinates"])}, "properties": q})
    return {"type": "FeatureCollection", "features": sorted(f, key=lambda x: x["properties"]["id"])}


def totals(rows):
    s = lambda **k: round(sum(p["area_ha"] for p in rows if all(p[a] == b for a, b in k.items())), 1)
    return dict(patches=len(rows), area_ha=s(), long_standing_ha=s(ground="long_standing"), sandbar_ha=s(ground="sandbar"),
                unknown_ground_ha=s(ground="unknown"), bank_retreat_ha=s(kind="bank_retreat"), new_channel_ha=s(kind="new_channel"),
                deepest_retreat_m=max([p["depth_m"] for p in rows if p["depth_m"]], default=None))


def under_water_since(r, rows, dates):
    """For each patch, the first pass from which at least half of it stays under water."""
    t, _, _ = grid.frame(); share = {p["id"]: [] for p in rows}
    dates = [d for d in dates if r.single(d) not in r.unreadable]       # an image that cannot be read says nothing
    for d in dates:
        w = r.get(d)
        for p in rows:
            win = from_bounds(*p["geometry"].bounds, t).round_offsets().round_lengths()
            inside = ~geometry_mask([p["geometry"]], (int(win.height), int(win.width)), from_bounds_transform(win, t))
            share[p["id"]].append(w[win.toslices()][inside].mean())
    for p in rows:
        first = None
        for d, s in zip(reversed(dates), reversed(share[p["id"]])):
            if s < .5: break
            first = d
        p["under_water_since"] = first


def run(today=None, out=C.OUT, download=True):
    today = today or dt.date.today().isoformat()
    cat = {d: e for d, e in P.saved_catalogue(today, download).items() if d <= today}
    usable = [d for d in cat if cat[d]["coverage"] >= C.MIN_COVERAGE]
    now = season_of(usable[-1])
    want = P.wanted(cat, C.FIRST_YEAR, int(usable[-1][:4]), (now,)) | {d: cat[d] for d in usable[-2:]}
    if download:
        bad = P.fetch_all(want)
        if bad: raise RuntimeError(f"{len(bad)} passes could not be downloaded; keeping the last good data")
    r = River(cat); m = grid.mask(); have = [d for d in usable if P.path(d).exists()]
    last, before = have[-1], have[-2]

    history, by_year = [], {}
    for y in range(C.FIRST_YEAR + 1, now + 1):
        post = r.season("post", y)
        if post is None or None in (r.season("dry", y - 1), r.season("dry", y), r.season("post", y - 1)): continue
        rows = year_patches(r, y, post, keep=y < now)
        by_year[y] = rows
        history.append(dict(season=y, images=r.used[post], satellites=sorted({cat[d]["satellite"] for d in r.used[post]}),
                            river=totals(rows), unions={u: totals([p for p in rows if p["union"] == u]) for u in sorted({p["union"] for p in rows})}))
        print(y, history[-1]["river"], flush=True)

    b = baseline(r, now); done = by_year.get(now, [])
    if b is None: raise RuntimeError("no baseline for the current season")
    stable, old, valid = b
    a, z = r.get(r.single(before)), r.get(r.single(last)); valid_now = r.get(last, 1) & r.get(before, 1)
    dry = X.channel(r.get(r.season("dry", now)), m).sum()
    # From January to March wet rice fields look like water, so new loss is not looked for and results stay as of December.
    comparing = last[5:7] >= "04"
    rough = comparing and (bool(r.unreadable) or float(X.channel(z, m).sum()) / float(dry) < C.ROUGH_SHARE)      # both images are needed to compare
    already = np.zeros(m.shape, bool)
    if now in by_year:
        post = r.season("post", now); already = X.confirmed(stable & r.get(post, 1), r.get(post), m)
    w = [] if not comparing else patches(X.watch(stable & valid_now, [a, z], m, already), old, now, "watch", recent_water(r, now))
    ids, U, unions = grid.union_ids(), grid.unions(), []
    LL = U.to_crs(4326)
    share = np.bincount(ids[stable & z], minlength=len(U) + 1) / np.maximum(1, np.bincount(ids[stable], minlength=len(U) + 1))
    houses = buildings.near(already, X.channel(r.get(r.season("post", now)), m) if now in by_year else z, ids, len(U))
    for i, u in enumerate(U.itertuples()):
        blind = comparing and (rough or share[i + 1] > C.FLOOD_SHARE)
        if blind: w = [p for p in w if p["union"] != u.id]
        mine = [p for p in done if p["union"] == u.id]; looking = [p for p in w if p["union"] == u.id]
        state = "confirmed" if mine else "cannot_tell" if blind else "watch" if looking else "no_change_seen"
        g = LL.geometry.iloc[i]; c = g.representative_point()
        unions.append(dict(id=u.id, name_en=u.name_en, name_bn=u.name_bn, upazila_en=u.upazila_en, upazila_bn=u.upazila_bn,
                           district_en=u.district_en, district_bn=u.district_bn, center=[round(c.x, 4), round(c.y, 4)],
                           bbox=[round(v, 4) for v in g.bounds], state=state, latest_image_usable=not blind,
                           flooded_share=round(float(share[i + 1]), 3), confirmed=totals(mine), watch=totals(looking),
                           buildings_nearby=int(houses[i + 1]) if mine else None))
    season_passes = [d for d in have if season_of(d) == now and d >= f"{now}-{C.MONSOON[0]}"]
    under_water_since(r, done, season_passes); under_water_since(r, w, season_passes)
    states = [u["state"] for u in unions]
    latest = dict(schema=1, generated_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), method=C.METHOD,
                  latest_image=last, previous_image=before, compared_image=last if comparing else r.used[r.season("post", now)][-1], satellite=cat[last]["satellite"], track=C.ORBIT, season=now,
                  season_confirmed=now in by_year, image_problem="rough_water" if rough else None, stale_after_days=C.STALE_DAYS,
                  unions={s: states.count(s) for s in ("confirmed", "watch", "cannot_tell", "no_change_seen")},
                  confirmed=totals(done), watch=totals(w), smallest_area_ha=C.MIN_PATCH_PX / 100, pixel_m=C.RES,
                  thresholds_db=dict(sorted(r.threshold.items())),
                  source="Copernicus Sentinel-1, RTC by Microsoft Planetary Computer")
    files = {"latest.json": latest, "areas.geojson": geojson(done + w), "edges.geojson": edges.collection(r, now), "history.json": dict(schema=1, method=C.METHOD, first_season=history[0]["season"], seasons=history),
             "unions.json": dict(schema=1, latest_image=last, unions=unions)}
    files |= {f"areas/{y}.geojson": geojson([p | {"under_water_since": None} for p in rows]) for y, rows in by_year.items() if y != now}
    publish(files, out)
    return latest


def publish(files, out):
    """Write to a side folder, validate, and only then replace the live files."""
    tmp = out.with_name(out.name + ".new"); shutil.rmtree(tmp, ignore_errors=True)
    for name, data in files.items():
        f = tmp / name; f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf8")
    validate.check(tmp, out if out.exists() else None)
    old = out.with_name(out.name + ".old"); shutil.rmtree(old, ignore_errors=True)
    if out.exists(): out.rename(old)
    tmp.rename(out); shutil.rmtree(old, ignore_errors=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--today"); a.add_argument("--offline", action="store_true")
    a = a.parse_args(); print(json.dumps(run(a.today, download=not a.offline), indent=1))
