"""Build small web fonts from the open-source originals (SIL Open Font License).

Headings: Anek Bangla, fixed at its widest and bold.
Text: Hind Siliguri. Both keep every Bangla letter and conjunct.
    python tools/fonts.py      (needs fonttools, brotli)
"""
from io import BytesIO
from pathlib import Path
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).resolve().parents[1]; FS = HERE / "node_modules"; OUT = HERE / "public" / "fonts"; OUT.mkdir(parents=True, exist_ok=True)


def save(font, name):
    font.flavor = "woff2"; font.save(OUT / name); print(name, (OUT / name).stat().st_size)


def heading(src, unicodes, name):
    """Fix the width and weight, then keep all joining rules. Dropping "unused" shapes breaks conjuncts."""
    f = instantiateVariableFont(TTFont(src), {"wdth": 125, "wght": 700}); b = BytesIO(); f.flavor = None; f.save(b); b.seek(0)
    body(b, name, unicodes)


def body(src, name, unicodes):
    f = TTFont(src); o = Options(); o.layout_features = ["*"]; o.hinting = False
    s = Subsetter(o); s.populate(unicodes=unicodes); s.subset(f); save(f, name)


A = FS / "@fontsource-variable/anek-bangla/files"; H = FS / "@fontsource/hind-siliguri/files"
BANGLA = [*range(0x980, 0xA00), 0x200C, 0x200D, 0x25CC, 0x964, 0x965]
LATIN = [*range(0x20, 0x7F), 0x2013, 0x2019, 0x2026, 0xA0]
heading(A / "anek-bangla-bengali-standard-normal.woff2", BANGLA, "anek-bn.woff2")
heading(A / "anek-bangla-latin-standard-normal.woff2", LATIN, "anek-en.woff2")
body(H / "hind-siliguri-bengali-400-normal.woff2", "hind-bn.woff2", BANGLA)
body(H / "hind-siliguri-latin-400-normal.woff2", "hind-en.woff2", LATIN)
