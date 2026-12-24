"""Final comparison on the hand-corrected test tiles, on the CPU, exactly as the live site would run it.

    python -m teesta.ml.test        writes data/model_test.json and says whether the model may go live
Run it once per trained model. Do not tune anything on what it prints.
"""
import base64, json
import numpy as np
from .. import config as C
from . import score
from .data import HERE, TILE
from .label import DONE


def radar_input(codes, base):
    """Same numbers as model.inputs, without PyTorch: the live pipeline only needs ONNX Runtime."""
    c = codes.astype("f4"); ok = c > 0
    return np.stack([np.where(ok, np.clip((c - np.asarray(base, "f4").reshape(-1, 1, 1)) / 8 / 5, -2, 4), 0), ok], 1).astype("f4")


def predict(file, codes, base):
    import onnxruntime as ort
    run = ort.InferenceSession(str(file), providers=["CPUExecutionProvider"])
    return np.concatenate([run.run(None, {"radar": radar_input(codes[i:i + 8], base[i:i + 8])})[0] > 0 for i in range(0, len(codes), 8)]) & (codes > 0)


def main():
    if not DONE.exists(): raise SystemExit("the test tiles are not corrected yet: see teesta.ml.label")
    tiles = json.loads(DONE.read_text()); z = np.load(HERE / "tiles.npz")
    place = {f"{a}_{b}_{c}": i for i, (a, b, c) in enumerate(zip(z["s1"], z["row"], z["col"]))}; k = [place[t["id"]] for t in tiles]
    if set(z["part"][k]) != {"test"}: raise SystemExit("a tile outside the test part was found")
    x, base = z["x"][k], z["base"][k]; hand = np.stack([np.frombuffer(base64.b64decode(t["label"]), "uint8").reshape(TILE, TILE) for t in tiles])
    new = score.counts(predict(HERE / "models" / "water.onnx", x, base), hand); old = score.counts(np.stack([score.simple(a, b) for a, b in zip(x, base)]), hand)
    out = score.verdict(new, old, np.array([t["satellite"] == "S1D" for t in tiles])); out["automatic_label"] = score.summary(score.counts(z["y"][k] == 1, hand))
    out["training"] = json.loads((HERE / "models" / "report.json").read_text())
    if out["training"]["settings"]["quick"]: raise SystemExit("this model is only a quick trial; train it fully first")
    (C.ROOT / "data" / "model_test.json").write_text(json.dumps(out, indent=1)); print(json.dumps({a: b for a, b in out.items() if a != "training"}, indent=1))
    print("\nThe model may go live." if out["go_live"] else "\nThe simple method stays live.")


if __name__ == "__main__": main()
