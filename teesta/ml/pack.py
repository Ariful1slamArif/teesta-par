"""python -m teesta.ml.pack: one zip for Colab or Kaggle with the training code and tiles. Test tiles are left out."""
import io, zipfile
import numpy as np
from .. import config as C
from .data import HERE


def main():
    z = np.load(HERE / "tiles.npz"); k = z["part"] != "test"; b = io.BytesIO(); np.savez_compressed(b, **{n: z[n][k] for n in z.files})
    out = C.ROOT / "labelling" / "teesta-training.zip"; out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as f:
        for p in sorted((C.ROOT / "teesta").rglob("*.py")): f.write(p, p.relative_to(C.ROOT).as_posix())
        for p in sorted((C.ROOT / "config").glob("*")): f.write(p, f"config/{p.name}")
        f.writestr(zipfile.ZipInfo("data/cache/ml/tiles.npz"), b.getvalue())
    print(out, out.stat().st_size // 2**20, "MB,", int(k.sum()), "tiles")


if __name__ == "__main__": main()
