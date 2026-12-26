#!/usr/bin/env python3
"""PoC 3 - a software feedback loop: AIMD congestion control (Chiu & Jain).

Two flows share a link of capacity C. Each step every flow gets the same
one-bit feedback (overloaded or not) and updates its rate with one of four
linear control laws. Only additive-increase / multiplicative-decrease (AIMD)
moves the system to the fair *and* efficient point; MIMD keeps the initial
ratio of rates and AIAD keeps their initial difference.

Usage: aimd_fairness.py [--out DIR] [--no-plot]
Exit code 0 only if every claimed behaviour is observed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "algorithms"))
from cybernetics.aimd import LAWS, X0, C, jain, simulate  # noqa: E402

HERE = Path(__file__).resolve().parent.parent  # applied-cybernetics/
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=HERE)
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()

    traj = {law: simulate(law) for law in LAWS}
    j0 = jain(np.array(X0))
    res = {"capacity": C, "x0": X0, "jain_initial": round(j0, 4), "laws": {}}
    for law, xs in traj.items():
        tail = xs[-200:]
        res["laws"][law] = {
            "jain_tail_mean": round(float(np.mean([jain(x) for x in tail])), 4),
            "utilisation_tail_mean": round(float(tail.sum(axis=1).mean() / C), 4),
            "rate_ratio_final": float(f"{xs[-1, 0] / max(xs[-1, 1], 1e-9):.4g}"),
        }
    r = res["laws"]
    checks = {
        "AIMD converges to fairness (Jain > 0.99)": r["AIMD"]["jain_tail_mean"] > 0.99,
        "AIMD stays efficient (utilisation > 0.7)": r["AIMD"]["utilisation_tail_mean"] > 0.7,
        "MIMD keeps the initial unfairness (|J - J0| < 0.02)": abs(r["MIMD"]["jain_tail_mean"] - j0) < 0.02,
        "AIAD does not reach fairness (Jain < 0.9)": r["AIAD"]["jain_tail_mean"] < 0.9,
    }
    checks = {k: bool(v) for k, v in checks.items()}
    res["checks"] = checks
    (args.out / "results").mkdir(parents=True, exist_ok=True)
    (args.out / "results" / "aimd_fairness.json").write_text(json.dumps(res, indent=2) + "\n")

    if not args.no_plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig_dir = args.out / "figures"
        fig_dir.mkdir(parents=True, exist_ok=True)
        fig, ax = plt.subplots(figsize=(5.5, 5.2))
        for law, xs in traj.items():
            ax.plot(xs[:, 0], xs[:, 1], lw=0.8, label=f"{law} (J={r[law]['jain_tail_mean']:.2f})")
        ax.plot([0, C], [0, C], "k:", lw=0.8, label="fairness line x1 = x2")
        ax.plot([0, C], [C, 0], "k--", lw=0.8, label="efficiency line x1 + x2 = C")
        ax.plot(*X0, "ko")
        ax.set_xlim(0, C * 1.05)
        ax.set_ylim(0, C * 1.05)
        ax.set_xlabel("rate of flow 1")
        ax.set_ylabel("rate of flow 2")
        ax.set_title("Chiu–Jain phase plot: 2 flows, 1-bit feedback")
        ax.legend(fontsize=8, loc="upper right")
        fig.tight_layout()
        fig.savefig(fig_dir / "fig5-aimd.png", dpi=120)
        plt.close(fig)

    width = max(map(len, checks))
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name:<{width}}")
    print(json.dumps({k: v for k, v in res.items() if k != "checks"}, indent=1))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
