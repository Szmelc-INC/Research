#!/usr/bin/env python3
"""Does PoC 2 hold beyond its one problem? The learning-rate controllers over many random problems.

PoC 2 shows one problem (seed 3), where the hypergradient controller works at beta = 0.01 and fails at
beta = 0.1. This script repeats it over many problem seeds and more values of beta.

Usage: lr_seed_sweep.py [--out DIR] [--seeds N]
Exit code 0 only if every claimed behaviour is observed.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # small matrices: the seeds run in parallel instead
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "algorithms"))
from cybernetics import learning_rate as lr  # noqa: E402

HERE = Path(__file__).resolve().parent.parent  # applied-cybernetics/
BETAS = (0.003, 0.01, 0.03, 0.1, 0.3)
RULES = {**{f"beta={b}": b for b in BETAS}, "bold-driver": None}


def one_problem(seed: int) -> dict[str, tuple[int | None, float, float]]:
    """Per rule: iterations to the target (None = missed), late gain and largest gain relative to the edge."""
    X, y = lr.make_problem(seed)
    w = lr.newton_opt(X, y)
    star, _ = lr.loss_grad(w, X, y)
    edge = 2 / np.linalg.eigvalsh(lr.hessian(w, X)).max()
    eta0 = 0.05 / (np.linalg.eigvalsh(X.T @ X / (4 * len(X))).max() + lr.REG)
    out = {}
    for name, beta in RULES.items():
        if beta is not None:
            lr.BETA[name] = beta
        _, etas, reached = lr.run(X, y, star, name, eta0)
        out[name] = (reached, float(np.median(etas[-200:]) / edge), float(etas.max() / edge))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=HERE)
    ap.add_argument("--seeds", type=int, default=200)
    args = ap.parse_args()
    with Pool(max(1, min(8, (os.cpu_count() or 2) // 2))) as pool:
        runs = pool.map(one_problem, range(args.seeds))
    res: dict = {"seeds": args.seeds, "max_iterations": lr.MAX_IT, "rules": {}}
    for name in RULES:
        its, late, peak = zip(*(r[name] for r in runs))
        hit = [i for i in its if i is not None]
        res["rules"][name] = {
            "missed_target": round(1 - len(hit) / len(its), 3),
            "median_iterations_when_reached": float(np.median(hit)) if hit else None,
            "late_gain_within_10pct_of_edge": round(float(np.mean(np.abs(np.array(late) - 1) <= 0.1)), 3),
            "median_peak_gain_over_edge": round(float(np.median(peak)), 2),
        }
    r = res["rules"]
    late = {name: x["late_gain_within_10pct_of_edge"] for name, x in r.items()}
    res["checks"] = {
        "slow controllers and the bold driver settle within 10 % of the edge on nearly every problem":
            min(late[n] for n in ("beta=0.003", "beta=0.01", "beta=0.03", "bold-driver")) > 0.95,
        "fast controllers rarely do": max(late["beta=0.1"], late["beta=0.3"]) < 0.3,
        "beta=0.01 reaches the target on every problem": r["beta=0.01"]["missed_target"] == 0,
        "bold driver reaches the target on every problem": r["bold-driver"]["missed_target"] == 0,
        "beta=0.1 misses it on many problems, not on all": 0.2 < r["beta=0.1"]["missed_target"] < 0.8,
        "a faster outer loop is not always worse: beta=0.3 misses less often than beta=0.1":
            r["beta=0.3"]["missed_target"] < r["beta=0.1"]["missed_target"],
    }
    (args.out / "results").mkdir(parents=True, exist_ok=True)
    (args.out / "results" / "lr_seed_sweep.json").write_text(json.dumps(res, indent=2) + "\n")
    for name, passed in res["checks"].items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(json.dumps(res["rules"], indent=1))
    return 0 if all(res["checks"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
