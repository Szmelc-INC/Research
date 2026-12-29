#!/usr/bin/env python3
"""PoC 2 - the learning rate as a regulated variable (machine learning).

Full-batch gradient descent on an ill-conditioned, L2-regularised logistic
regression (synthetic, fixed seed). The optimiser is the first-order loop
(theta is driven by the gradient error signal); a learning-rate controller is
the second-order loop that tunes the gain of the first one. Compared:

  fixed-small   eta = 0.05 / L   (deliberately poor gain; both controllers start here)
  fixed-1/L     eta = 1 / L      (textbook safe step; L is a global smoothness bound)
  oracle        eta = 2 / (lambda_max + lambda_min) of H*  (needs the Hessian at the optimum)
  fixed-large   eta = 2.5 / lambda_max(H*)  (beyond the local stability edge)
  hd-slow       hypergradient feedback, cosine-normalised multiplicative form:
                eta_t = eta_{t-1} * (1 + beta * cos(g_t, g_{t-1})), beta = 0.01
  hd-fast       the same controller with beta = 0.1 (fails on this problem; see lr_seed_sweep.py)
  bold-driver   loss feedback with asymmetric gains: eta *= 1.1 after a
                decrease, eta *= 0.5 and reject the step after an increase

Both controllers start from the same poor gain as fixed-small. The script
reports iterations to reach a loss gap <= 1e-6 and where the learned gain
settles relative to the local stability limit 2 / lambda_max(H*). Runs stop
at the floating-point floor (gap <= 1e-13).

Usage: adaptive_lr.py [--out DIR] [--no-plot]
Exit code 0 only if every claimed behaviour is observed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "algorithms"))
from cybernetics.learning_rate import BETA, REG, TARGET_GAP, D, N, hessian, loss_grad, make_problem, newton_opt, run  # noqa: E402

HERE = Path(__file__).resolve().parent.parent  # applied-cybernetics/
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=HERE)
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()

    X, y = make_problem()
    w_star = newton_opt(X, y)
    l_star, g_star = loss_grad(w_star, X, y)
    L_global = float(np.linalg.eigvalsh(X.T @ X / (4 * N)).max() + REG)
    eig_star = np.linalg.eigvalsh(hessian(w_star, X))
    lam_max, lam_min = float(eig_star.max()), float(eig_star.min())
    edge = 2 / lam_max

    rules = {"fixed-small": 0.05 / L_global, "fixed-1/L": 1 / L_global,
             "fixed-large": 2.5 / lam_max, "oracle": 2 / (lam_max + lam_min),
             "hd-slow": 0.05 / L_global, "hd-fast": 0.05 / L_global,
             "bold-driver": 0.05 / L_global}
    runs = {name: run(X, y, l_star, name if name in BETA or name == "bold-driver" else "fixed", eta0)
            for name, eta0 in rules.items()}

    res = {"problem": {"n": N, "d": D, "l2": REG, "loss_star": round(l_star, 8),
                       "grad_norm_star": float(f"{np.linalg.norm(g_star):.2e}"),
                       "L_global": round(L_global, 4),
                       "lambda_max_H_star": round(lam_max, 4), "lambda_min_H_star": round(lam_min, 5),
                       "condition_number": round(lam_max / lam_min, 1),
                       "stability_edge_2_over_lambda_max": round(edge, 4)},
           "runs": {}}
    for name, (gaps, etas, reached) in runs.items():
        tail = etas[-200:]
        res["runs"][name] = {
            "eta0": round(rules[name], 5), "iters_to_gap_1e-6": reached,
            "final_gap": float(f"{gaps[-1]:.3e}"),
            "iters_run": len(gaps), "eta_final": round(float(etas[-1]), 4),
            "eta_max_over_edge": round(float(etas.max()) / edge, 3),
            "eta_tail_median_over_edge": round(float(np.median(tail)) / edge, 3),
        }
    r = res["runs"]
    checks = {
        "fixed-large starts beyond the stability edge": rules["fixed-large"] > edge,
        "fixed-large never reaches the target": r["fixed-large"]["iters_to_gap_1e-6"] is None,
        "fixed-small does not reach the target in the budget": r["fixed-small"]["iters_to_gap_1e-6"] is None,
        "hd-slow reaches the target": r["hd-slow"]["iters_to_gap_1e-6"] is not None,
        "fixed-1/L reaches the target (baseline is not vacuous)": r["fixed-1/L"]["iters_to_gap_1e-6"] is not None,
        "hd-slow gain settles within 10% of 2/lambda_max(H*)": abs(r["hd-slow"]["eta_tail_median_over_edge"] - 1) <= 0.1,
        "bold-driver gain settles within 10% of 2/lambda_max(H*)": abs(r["bold-driver"]["eta_tail_median_over_edge"] - 1) <= 0.1,
        "hd-fast misses the target on this problem": r["hd-fast"]["iters_to_gap_1e-6"] is None,
        "bold-driver reaches the target": r["bold-driver"]["iters_to_gap_1e-6"] is not None,
        "both controllers need fewer iterations than fixed-1/L": all(
            r[c]["iters_to_gap_1e-6"] is not None and r["fixed-1/L"]["iters_to_gap_1e-6"] is not None
            and r[c]["iters_to_gap_1e-6"] < r["fixed-1/L"]["iters_to_gap_1e-6"]
            for c in ("hd-slow", "bold-driver")),
        "both controllers within 2x of the oracle step (which needs H*)": all(
            r[c]["iters_to_gap_1e-6"] is not None and r["oracle"]["iters_to_gap_1e-6"] is not None
            and r[c]["iters_to_gap_1e-6"] <= 2 * r["oracle"]["iters_to_gap_1e-6"]
            for c in ("hd-slow", "bold-driver")),
        "controllers raised the gain >= 10x": all(
            r[c]["eta_final"] >= 10 * rules[c] for c in ("hd-slow", "bold-driver")),
    }
    checks = {k: bool(v) for k, v in checks.items()}
    res["checks"] = checks
    (args.out / "results").mkdir(parents=True, exist_ok=True)
    (args.out / "results" / "adaptive_lr.json").write_text(json.dumps(res, indent=2) + "\n")

    if not args.no_plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig_dir = args.out / "figures"
        fig_dir.mkdir(parents=True, exist_ok=True)
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        for name, (gaps, etas, _) in runs.items():
            ax[0].semilogy(np.maximum(gaps, 1e-16), label=name, lw=1)
            ax[1].semilogy(etas, label=name, lw=1)
        ax[0].axhline(TARGET_GAP, color="k", ls=":", lw=0.8)
        ax[0].set_ylim(1e-16, 10)
        ax[0].set_xlabel("iteration")
        ax[0].set_ylabel("loss gap  L(θ) − L*")
        ax[0].set_title("Convergence")
        ax[1].axhline(edge, color="red", ls="--", lw=0.8, label="2 / λmax(H*)")
        ax[1].axhline(1 / L_global, color="grey", ls=":", lw=0.8, label="1 / L (global)")
        ax[1].set_xlabel("iteration")
        ax[1].set_ylabel("learning rate η")
        ax[1].set_title("Gain trajectory (second-order loop)")
        ax[1].legend(fontsize=8)
        ax[0].legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(fig_dir / "fig4-adaptive-lr.png", dpi=120)
        plt.close(fig)

    width = max(map(len, checks))
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name:<{width}}")
    print(json.dumps({k: v for k, v in res.items() if k != "checks"}, indent=1))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
