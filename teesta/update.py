"""The daily job: look for a new pass, rebuild if there is one, and say what happened.

    python -m teesta.update            0 = fine (new data or nothing new), other = failed and data/out is untouched
In GitHub Actions it also writes `changed`, `image` and `old` for the next steps.
"""
import argparse, datetime as dt, os
from . import build, config as C, passes as P, validate


def newest(cat, today):
    """The last pass that covers the river. A pass whose second half is not published yet is left for tomorrow."""
    return max((d for d, e in cat.items() if d <= today and e["coverage"] >= C.MIN_COVERAGE), default=None)


def decide(live, found, today, force=False):
    """(rebuild?, days since the newest image)"""
    if found is None or found < live: raise RuntimeError(f"the catalogue lists {found} as newest, but {live} is already live")
    return force or found > live, (dt.date.fromisoformat(today) - dt.date.fromisoformat(found)).days


def tell(**values):
    print(values, flush=True)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f: f.writelines(f"{k}={str(v).lower() if isinstance(v, bool) else v}\n" for k, v in values.items())


def main(today=None, force=False):
    today = today or dt.datetime.now(dt.timezone.utc).date().isoformat(); live = validate.check(C.OUT)["latest_image"]
    cat = P.saved_catalogue(today); found = newest(cat, today); go, age = decide(live, found, today, force)
    if go:
        build.run(today, C.OUT); live = validate.check(C.OUT)["latest_image"]
        if live != found: raise RuntimeError(f"rebuilt for {found}, but the result says {live}")
    tell(changed=go, image=live, age=age, old=age > C.STALE_DAYS)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--today"); a.add_argument("--force", action="store_true"); main(**vars(a.parse_args()))
