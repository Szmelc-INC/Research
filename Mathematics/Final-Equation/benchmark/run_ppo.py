#!/usr/bin/env python3
"""Train every PPO condition on the same step budget and write results/ppo_{runs,summary,lambda}.tsv.

Each invocation starts from scratch: rows of different budgets or torch versions never mix.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys

os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.dont_write_bytecode = True  # `make check` rejects files missing from the manifest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch

from ppo import random_search_seed, train_ppo_seed

REGIMES = {
    "h30_clip": dict(horizon=30, clip_max=1e6),
    "h15_clip": dict(horizon=15, clip_max=1e6),
    "h15_noclip": dict(horizon=15, clip_max=None),
    "h30_noclip": dict(horizon=30, clip_max=None),
}
CONDITIONS: dict[str, dict] = {}
for _name, _kw in REGIMES.items():
    CONDITIONS[f"{_name}_random_search"] = dict(kind="random", **_kw)
    CONDITIONS[f"{_name}_lambda0"] = dict(accel_lambda=0.0, **_kw)
    CONDITIONS[f"{_name}_lambda05"] = dict(accel_lambda=0.5, **_kw)
CONDITIONS |= {
    # The paper does not say which λ the "Linear-Additive PPO" row uses; λ = 0 = no second-order term.
    "h30_clip_linear_additive": dict(accel_lambda=0.0, zero_B=True),
    "h30_clip_shared_backbone": dict(accel_lambda=0.5, shared_backbone=True),
    "h30_clip_no_entropy_anneal": dict(accel_lambda=0.5, entropy_anneal=False),
    "h30_clip_no_debt_cliff": dict(accel_lambda=0.5, debt_cliff_kappa=0.0),
}
METRICS = ("argmax_phi", "sampled_phi_mean", "sampled_phi_median", "best_train_phi")


def run_one(task):
    np.seterr(over="ignore")  # unclipped states overflow in intermediate products
    name, seed, steps = task
    torch.set_num_threads(1)
    kw = dict(CONDITIONS[name])
    fn = random_search_seed if kw.pop("kind", "ppo") == "random" else train_ppo_seed
    return {"condition": name, "seed": seed, "steps": steps, "torch": torch.__version__,
            **fn(seed=seed, total_steps=steps, **kw)}


def write(path: Path, rows: list[dict]) -> None:
    fields = max((list(r) for r in rows), key=len)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fields, delimiter="\t", restval="", lineterminator="\n")
        w.writeheader()
        w.writerows({k: f"{v:.6g}" if isinstance(v, float) else v for k, v in r.items()} for r in rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--steps", type=int, default=60_000)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 4))
    ap.add_argument("--outdir", type=Path, default=Path(__file__).resolve().parent / "results")
    args = ap.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)

    tasks = [(c, s, args.steps) for c in CONDITIONS for s in range(args.seeds)]
    with ProcessPoolExecutor(args.workers) as ex:
        rows = list(ex.map(run_one, tasks, chunksize=1))
    write(args.outdir / "ppo_runs.tsv", rows)

    col = {(c, m): np.array([r[m] for r in rows if r["condition"] == c and m in r])
           for c in CONDITIONS for m in METRICS}
    summary = []
    for (c, m), v in col.items():
        if v.size:
            q25, med, q75 = np.percentile(v, [25, 50, 75])
            summary.append({"condition": c, "metric": m, "n": v.size, "median": float(med), "q25": float(q25),
                            "q75": float(q75), "min": float(v.min()), "max": float(v.max()),
                            "mean": float(v.mean()), "sd": float(v.std(ddof=1)) if v.size > 1 else 0.0})
    write(args.outdir / "ppo_summary.tsv", summary)

    rng = np.random.default_rng(0)
    diffs = []
    for name in REGIMES:
        for m in METRICS:
            a, b = col[f"{name}_lambda0", m], col[f"{name}_lambda05", m]
            i = rng.integers(0, a.size, (10_000, a.size))
            j = rng.integers(0, b.size, (10_000, b.size))
            row = {"regime": name, "metric": m, "n": a.size}
            for stat, f in (("median", np.median), ("mean", np.mean)):
                lo, hi = np.percentile(f(b[j], axis=1) - f(a[i], axis=1), [2.5, 97.5])
                row |= {f"d_{stat}": float(f(b) - f(a)), f"d_{stat}_lo": float(lo), f"d_{stat}_hi": float(hi)}
            diffs.append(row)
    write(args.outdir / "ppo_lambda.tsv", diffs)


if __name__ == "__main__":
    main()
