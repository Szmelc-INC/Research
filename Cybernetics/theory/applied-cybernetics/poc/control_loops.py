#!/usr/bin/env python3
"""PoC 1 - first- and second-order feedback loops (control theory / mathematics).

Three experiments, all deterministic (fixed seeds):

  A. P vs PI vs PID on a first-order plant with a load disturbance and actuator
     saturation. Checks the analytic steady-state error of P control and the
     zero steady-state error of integral action (internal model principle).
  B. Dead time sets a hard ceiling on loop gain: the critical P gain of a
     first-order-plus-dead-time plant is computed analytically and verified by
     simulation just below and just above it.
  C. Ashby's homeostat (ultrastability): a linear 4-unit system whose units
     re-randomize their input weights ("uniselector" step) whenever their
     essential variable leaves its bounds. The environment is changed twice;
     the ultrastable system re-stabilizes, the same system without the second
     loop does not.

Usage: control_loops.py [--out DIR] [--no-plot]
Exit code 0 only if every claimed behaviour is observed.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "algorithms"))
from cybernetics.deadtime import critical_gain, envelope_ratio, simulate_delay  # noqa: E402
from cybernetics.homeostat import BOUND, ENV_CHANGES, homeostat  # noqa: E402
from cybernetics.pid import D_STEP, K_PLANT, T_DIST, TAU, simulate_pid, step_metrics  # noqa: E402

HERE = Path(__file__).resolve().parent.parent  # applied-cybernetics/

# ------------------------------------------------------------------ main ----
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=HERE)
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()
    ok = True
    res: dict = {}

    # A
    gains = {"P": (2.0, 0.0, 0.0), "PI": (2.0, 0.5, 0.0), "PID": (2.0, 0.5, 1.0)}
    runs = {name: simulate_pid(*g) for name, g in gains.items()}
    res["A_pid"] = {name: {"gains": dict(zip(("kp", "ki", "kd"), gains[name])),
                           **step_metrics(t, y)} for name, (t, y, _) in runs.items()}
    kp = gains["P"][0]
    theory_pre = 1.0 / (1 + K_PLANT * kp)
    theory_post = (1.0 - K_PLANT * D_STEP) / (1 + K_PLANT * kp)
    res["A_pid"]["P_theory"] = {"e_ss_before_dist": round(theory_pre, 4),
                                "e_ss_after_dist": round(theory_post, 4)}
    a = res["A_pid"]
    checks = {
        "P e_ss matches 1/(1+K*Kp)": abs(a["P"]["e_ss_before_dist"] - theory_pre) < 0.01,
        "P e_ss after disturbance matches (1-K*d)/(1+K*Kp)": abs(a["P"]["e_ss_after_dist"] - theory_post) < 0.01,
        "PI rejects step disturbance (|e_ss|<0.01)": abs(a["PI"]["e_ss_after_dist"]) < 0.01,
        "PID rejects step disturbance (|e_ss|<0.01)": abs(a["PID"]["e_ss_after_dist"]) < 0.01,
        "D term lowers overshoot vs PI (same Kp, Ki)": a["PID"]["overshoot_pct"] <= a["PI"]["overshoot_pct"],
    }

    # B
    delay = 1.0
    ku, wu = critical_gain(TAU, K_PLANT, delay)
    below = simulate_delay(0.9 * ku, delay)
    above = simulate_delay(1.1 * ku, delay)
    r_below, r_above = envelope_ratio(*below), envelope_ratio(*above)
    res["B_dead_time"] = {"delay_s": delay, "critical_kp": round(ku, 4),
                          "crossover_rad_s": round(wu, 4),
                          "oscillation_period_s": round(2 * math.pi / wu, 3),
                          "envelope_ratio_0.9Ku": round(r_below, 4),
                          "envelope_ratio_1.1Ku": round(r_above, 4)}
    checks["0.9*Ku decays (envelope ratio < 1)"] = r_below < 1.0
    checks["1.1*Ku grows (envelope ratio > 1)"] = r_above > 1.0

    # C
    ultra = homeostat(True)
    plain = homeostat(False)
    res["C_homeostat"] = {"ultrastable": ultra[4], "single_loop": plain[4],
                          "total_uniselector_steps": len(ultra[3])}
    for i, ep in enumerate(ultra[4]):
        checks[f"ultrastable epoch {i}: stable at end"] = ep["max_re_eig_at_end"] < 0
        checks[f"ultrastable epoch {i}: essential vars in bounds"] = ep["essential_vars_in_bounds_last20s"]
    checks["single-loop system: in bounds before the first env change"] = plain[4][0]["essential_vars_in_bounds_last20s"]
    checks["single-loop system: out of bounds after every env change"] = not any(
        ep["essential_vars_in_bounds_last20s"] for ep in plain[4][1:])

    checks = {k: bool(v) for k, v in checks.items()}
    res["checks"] = checks
    ok = all(checks.values())
    (args.out / "results").mkdir(parents=True, exist_ok=True)
    (args.out / "results" / "control_loops.json").write_text(json.dumps(res, indent=2) + "\n")

    if not args.no_plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig_dir = args.out / "figures"
        fig_dir.mkdir(parents=True, exist_ok=True)

        fig, ax = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
        for name, (t, y, u) in runs.items():
            ax[0].plot(t, y, label=name)
            ax[1].plot(t, u, label=name)
        ax[0].axhline(1.0, color="k", lw=0.8, ls="--")
        ax[0].axvline(T_DIST, color="grey", lw=0.8, ls=":")
        ax[0].set_ylabel("output y")
        ax[0].set_title("A. P / PI / PID: step setpoint, load disturbance at t=30 s")
        ax[0].legend()
        ax[1].set_ylabel("control u (saturated at ±5)")
        ax[1].set_xlabel("time [s]")
        fig.tight_layout()
        fig.savefig(fig_dir / "fig1-pid.png", dpi=120)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(8, 3.5))
        ax.plot(*below, label=f"Kp = 0.9·Ku = {0.9 * ku:.2f}")
        ax.plot(*above, label=f"Kp = 1.1·Ku = {1.1 * ku:.2f}")
        ax.set_ylim(-1.5, 2.5)
        ax.set_title(f"B. P control with {delay:.0f} s dead time: critical gain Ku = {ku:.3f}")
        ax.set_xlabel("time [s]")
        ax.set_ylabel("output y")
        ax.legend()
        fig.tight_layout()
        fig.savefig(fig_dir / "fig2-dead-time.png", dpi=120)
        plt.close(fig)

        fig, ax = plt.subplots(2, 2, figsize=(11, 6), sharex=True,
                               gridspec_kw={"height_ratios": [3, 1.3]})
        for col, (name, run) in enumerate((("ultrastable (double loop)", ultra),
                                           ("single loop (no uniselector)", plain))):
            t, xs, me, st, _ = run
            ax[0, col].plot(t, xs, lw=0.8)
            ax[0, col].axhspan(-BOUND, BOUND, color="green", alpha=0.07)
            for s, _i in st:
                ax[0, col].axvline(s, color="red", lw=0.4, alpha=0.5)
            ax[0, col].set_ylim(-3, 3)
            ax[0, col].set_title(f"C. {name}: {len(st)} uniselector steps")
            ax[1, col].plot(t, me, color="k", lw=0.8)
            ax[1, col].axhline(0, color="red", lw=0.6, ls="--")
            ax[1, col].set_xlabel("time")
            for tc in ENV_CHANGES:
                ax[0, col].axvline(tc, color="k", lw=1.0, ls="--")
                ax[1, col].axvline(tc, color="k", lw=1.0, ls="--")
        ax[0, 0].set_ylabel("essential variables x_i")
        ax[1, 0].set_ylabel("max Re λ(A)")
        fig.tight_layout()
        fig.savefig(fig_dir / "fig3-homeostat.png", dpi=120)
        plt.close(fig)

    width = max(map(len, checks))
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name:<{width}}")
    print(json.dumps({k: v for k, v in res.items() if k != "checks"}, indent=1)[:4000])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
