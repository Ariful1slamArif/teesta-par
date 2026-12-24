"""Train a large teacher, then a small student that learns from the labels and from the teacher.

    python -m teesta.ml.train [--epochs 40] [--quick]
Three models are compared on the validation tiles: teacher, student taught by the teacher, and the same
student without a teacher, so the effect of distillation can be seen. Epoch and cut-off are chosen on
validation only. The test tiles are not opened here.
"""
import argparse, json, time
import numpy as np, torch
from torch.nn import functional as F
from . import score
from .data import HERE, IGNORE
from .model import STUDENT, TEACHER, UNet, inputs, size

OUT = HERE / "models"
T, SOFT = 2.0, 0.7          # distillation temperature, and weight of the teacher against the labels
DEV = "cuda" if torch.cuda.is_available() else "cpu"


def load(part):
    z = np.load(HERE / "tiles.npz"); k = z["part"] == part
    return {n: z[n][k] for n in ("x", "y", "base", "sat")}


def batch(d, k, rng=None):
    x, y, b = d["x"][k], d["y"][k], d["base"][k].astype("f4")
    if rng is not None:
        r, f = rng.integers(4), rng.integers(2); x, y = (np.rot90(a, r, (1, 2)) for a in (x, y))
        if f: x, y = x[:, ::-1], y[:, ::-1]
        b = b + rng.normal(0, 6, len(b)).astype("f4")          # +-0.75 dB: the river level is never found exactly
    x = inputs(x.copy(), b)
    if rng is not None:                                         # contrast and extra speckle: other satellites, wind, wet soil
        g = lambda s: torch.as_tensor(rng.normal(0, s, (len(b), 1, 1)).astype("f4"))
        x[:, 0] = torch.where(x[:, 1] > 0, x[:, 0] * (1 + g(.08)) + torch.randn_like(x[:, 0]) * .06 * rng.random(), 0.)
    return x.to(DEV, non_blocking=True), torch.as_tensor(y.copy()).to(DEV)


def loss(logit, y, soft=None):
    ok = (y != IGNORE).float(); t = (y == 1).float(); n = ok.sum().clamp(min=1)
    p = torch.sigmoid(logit) * ok; t = t * ok
    hard = (F.binary_cross_entropy_with_logits(logit, t, reduction="none") * ok).sum() / n + 1 - (2 * (p * t).sum() + 1) / (p.sum() + t.sum() + 1)
    if soft is None: return hard
    learn = (F.binary_cross_entropy_with_logits(logit / T, torch.sigmoid(soft / T), reduction="none") * ok).sum() / n * T * T
    return (1 - SOFT) * hard + SOFT * learn


@torch.no_grad()
def logits(model, d, step=64):
    model.eval(); return np.concatenate([model(batch(d, np.arange(i, min(i + step, len(d["x"]))))[0]).float().cpu().numpy() for i in range(0, len(d["x"]), step)])


def fit(name, widths, tr, va, epochs, teacher=None, seed=0, size_=32):
    torch.manual_seed(seed); rng = np.random.default_rng(seed); model = UNet(widths).to(DEV); n = len(tr["x"]); steps = max(1, n // size_)
    opt = torch.optim.AdamW(model.parameters(), 3e-3, weight_decay=1e-3); plan = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=epochs * steps)
    best, t0, half = (-1,), time.time(), torch.amp.GradScaler(DEV, enabled=DEV == "cuda")
    print(f"\n{name}: {size(model):,} weights, {n} tiles, {DEV}", flush=True)
    for e in range(1, epochs + 1):
        model.train(); total = 0.; order = rng.permutation(n)
        for i in range(steps):
            x, y = batch(tr, np.sort(order[i * size_:(i + 1) * size_]), rng)
            with torch.autocast(DEV, enabled=DEV == "cuda"):
                soft = None
                if teacher is not None:
                    with torch.no_grad(): soft = teacher(x)
                out = model(x)
            v = loss(out.float(), y, None if soft is None else soft.float())
            opt.zero_grad(set_to_none=True); half.scale(v).backward(); half.step(opt); half.update(); plan.step(); total += v.item()
        if e % 2 and e != epochs: continue
        z = logits(model, va); found = [(score.summary(score.counts(z > c, va["y"])), c) for c in (-1.5, -1, -.5, 0, .5, 1, 1.5)]
        s, c = max(found, key=lambda q: q[0]["f1"])
        if s["f1"] > best[0]: best = s["f1"], c, e, s, {k: q.detach().cpu().clone() for k, q in model.state_dict().items()}
        print(f"  epoch {e:3}  loss {total / steps:.3f}  validation F1 {s['f1']:.4f} at cut {c}  {time.time() - t0:.0f} s", flush=True)
    model.load_state_dict(best[4]); model.eval()
    return model, dict(weights=size(model), cut=best[1], epoch=best[2], validation=best[3])


def export(model, cut, file):
    """One self-contained ONNX file; any height and width that divide by 8. The cut-off is built in: above 0 means water."""
    import onnxruntime as ort
    class Cut(torch.nn.Module):
        def __init__(s): super().__init__(); s.m = model
        def forward(s, x): return s.m(x) - cut
    m = Cut().cpu().eval(); x = torch.randn(2, 2, 128, 128); d = torch.export.Dim
    p = torch.onnx.export(m, (x,), input_names=["radar"], output_names=["water"], dynamo=True, dynamic_shapes=({0: d("batch"), 2: 8 * d("h", min=2), 3: 8 * d("w", min=2)},))
    p.save(str(file), external_data=False)
    run = ort.InferenceSession(str(file), providers=["CPUExecutionProvider"]); worst = 0
    for shape in ((1, 2, 128, 128), (3, 2, 64, 256)):
        x = torch.randn(*shape)
        with torch.no_grad(): worst = max(worst, float(np.abs(run.run(None, {"radar": x.numpy()})[0] - m(x).numpy()).max()))
    if worst > 1e-3: raise RuntimeError(f"ONNX differs from PyTorch by {worst}")
    return file.stat().st_size


def main(epochs=40, quick=False):
    OUT.mkdir(parents=True, exist_ok=True); tr, va = load("train"), load("val")
    if quick:
        k = np.random.default_rng(0).permutation(len(tr["x"]))[:320]; tr = {n: v[k] for n, v in tr.items()}; epochs = 4
    old = np.stack([score.simple(a, b) for a, b in zip(va["x"], va["base"])]); report = {"simple": dict(validation=score.summary(score.counts(old, va["y"])))}
    print("simple method on validation", report["simple"]["validation"])
    big, report["teacher"] = fit("teacher", STUDENT if quick else TEACHER, tr, va, epochs)
    plain, report["student_alone"] = fit("student alone", STUDENT, tr, va, epochs)
    small, report["student"] = fit("student with teacher", STUDENT, tr, va, epochs, big)
    for name, m in (("teacher", big), ("student_alone", plain), ("student", small)): torch.save(m.state_dict(), OUT / f"{name}.pt")
    report["student"]["onnx_bytes"] = export(small, report["student"]["cut"], OUT / "water.onnx"); report["settings"] = dict(epochs=epochs, quick=quick, train_tiles=len(tr["x"]), val_tiles=len(va["x"]), temperature=T, soft=SOFT, torch=torch.__version__)
    (OUT / "report.json").write_text(json.dumps(report, indent=1)); print(json.dumps(report, indent=1))


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--epochs", type=int, default=40); a.add_argument("--quick", action="store_true"); main(**vars(a.parse_args()))
