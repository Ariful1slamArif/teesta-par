"""Cut a small base map (roads and water only) out of the free Protomaps build. Rarely needed.

    python -m teesta.basemap 20261223      (about 5 minutes; see https://maps.protomaps.com/builds for dates)
Map data: OpenStreetMap contributors, ODbL.
"""
import gzip, math, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import requests
from pmtiles.reader import Reader
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer
from . import config as C

BOX = (88.85, 25.35, 89.90, 26.40); ZOOMS = range(7, 14); KEEP = {b"roads", b"water"}
FILE = C.ROOT / "site" / "public" / "map" / "base.pmtiles"


def varint(b, i):
    n = s = 0
    while True:
        n |= (b[i] & 127) << s; s += 7; i += 1
        if b[i - 1] < 128: return n, i


def keep_layers(tile):
    """A vector tile is a list of layers (field 3), each with its name in field 1. Copy only the ones we draw."""
    b, i, out = gzip.decompress(tile), 0, b""
    while i < len(b):
        start = i; _, i = varint(b, i); n, i = varint(b, i); layer = b[i:i + n]; i += n
        j = 0
        while j < len(layer):
            tag, j = varint(layer, j)
            if tag & 7 == 0: _, j = varint(layer, j); continue
            size, j = varint(layer, j)
            if tag == 10 and layer[j:j + size] in KEEP: out += b[start:i]
            j += size
    return gzip.compress(out, 9, mtime=0) if out else None


def tiles(z):
    k = 2 ** z; x = lambda lon: int((lon + 180) / 360 * k)
    y = lambda lat: int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * k)
    return [(z, a, b) for a in range(x(BOX[0]), x(BOX[2]) + 1) for b in range(y(BOX[3]), y(BOX[1]) + 1)]


def source(day):
    seen, local = {}, threading.local()
    def get(offset, length):
        if (offset, length) in seen: return seen[offset, length]
        if not hasattr(local, "s"): local.s = requests.Session()
        for wait in (1, 2, 4, 8, 16):
            try:
                r = local.s.get(f"https://build.protomaps.com/{day}.pmtiles", headers={"Range": f"bytes={offset}-{offset + length - 1}"}, timeout=60)
                if r.status_code == 206: seen[offset, length] = r.content; return r.content
            except requests.RequestException: pass
            time.sleep(wait)
        raise RuntimeError("base map download failed")
    return Reader(get).get


def write(get):
    want = [t for z in ZOOMS for t in tiles(z)]
    with ThreadPoolExecutor(12) as pool: got = dict(zip(want, pool.map(lambda t: get(*t), want)))
    FILE.parent.mkdir(parents=True, exist_ok=True); e7 = [int(v * 1e7) for v in BOX]
    with open(FILE, "wb") as f:
        w = Writer(f)
        for t in sorted(want, key=lambda t: zxy_to_tileid(*t)):
            small = keep_layers(got[t]) if got[t] else None
            if small: w.write_tile(zxy_to_tileid(*t), small)
        w.finalize({"tile_type": TileType.MVT, "tile_compression": Compression.GZIP, "min_zoom": ZOOMS[0], "max_zoom": ZOOMS[-1],
                    "min_lon_e7": e7[0], "min_lat_e7": e7[1], "max_lon_e7": e7[2], "max_lat_e7": e7[3],
                    "center_zoom": 9, "center_lon_e7": (e7[0] + e7[2]) // 2, "center_lat_e7": (e7[1] + e7[3]) // 2},
                   {"attribution": "© OpenStreetMap", "vector_layers": [{"id": n.decode(), "fields": {}} for n in sorted(KEEP)]})
    print(FILE.name, FILE.stat().st_size // 1024, "KB")


if __name__ == "__main__": write(source(sys.argv[1]))
