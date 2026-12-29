"""Baseline policies for ProjectMDP: myopic greedy, uniform random, and beam search."""
from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True  # `make check` rejects files missing from the manifest

from env import ProjectMDP

NUM_ACTIONS = len(ProjectMDP.ACTION_NAMES)


def rollout_greedy(
    horizon: int = 30,
    accel_lambda: float = 0.5,
    clip_max: float | None = 1e6,
    zero_B: bool = False,
    debt_cliff_kappa: float = 0.25,
) -> dict:
    """Exact 1-step lookahead maximizing immediate delta_phi (breaking ties by action index)."""
    env = ProjectMDP(
        horizon=horizon,
        accel_lambda=accel_lambda,
        clip_max=clip_max,
        zero_B=zero_B,
        debt_cliff_kappa=debt_cliff_kappa,
    )
    env.reset()
    peak_accel = float("-inf")
    actions: list[int] = []
    for _ in range(horizon):
        snap = env.clone_state()
        best_a = 0
        best_phi = float("-inf")
        for a in range(NUM_ACTIONS):
            env.restore_state(snap)
            _, _, _, info = env.step(a)
            if info["phi"] > best_phi:
                best_phi = info["phi"]
                best_a = a
        env.restore_state(snap)
        _, _, _, info = env.step(best_a)
        actions.append(best_a)
        peak_accel = max(peak_accel, info["accel_phi"])

    s = info["metrics"]
    return {
        "policy": "myopic_greedy",
        "env_steps": horizon * NUM_ACTIONS,
        "horizon": horizon,
        "clip_max": "none" if clip_max is None else str(clip_max),
        "phi_final": float(info["phi"]),
        "peak_accel": float(peak_accel),
        "cap": float(s[0]),
        "res": float(s[1]),
        "qual": float(s[2]),
        "vel": float(s[3]),
        "reach": float(s[4]),
        "debt": float(s[5]),
        "actions": ",".join(ProjectMDP.ACTION_NAMES[a] for a in actions),
    }


def evaluate_random(
    n_episodes: int = 2000,
    seed: int = 0,
    horizon: int = 30,
    accel_lambda: float = 0.5,
    clip_max: float | None = 1e6,
    zero_B: bool = False,
    debt_cliff_kappa: float = 0.25,
) -> tuple[dict, list[dict]]:
    """Uniform random policy over the 5 macro-actions with 95% CI."""
    rng = np.random.default_rng(seed)
    env = ProjectMDP(
        horizon=horizon,
        accel_lambda=accel_lambda,
        clip_max=clip_max,
        zero_B=zero_B,
        debt_cliff_kappa=debt_cliff_kappa,
    )
    rows: list[dict] = []
    for ep in range(n_episodes):
        env.reset()
        peak_accel = float("-inf")
        acts = rng.integers(0, NUM_ACTIONS, size=horizon)
        for a in acts:
            _, _, _, info = env.step(int(a))
            peak_accel = max(peak_accel, info["accel_phi"])
        s = info["metrics"]
        rows.append(
            {
                "episode": ep,
                "phi_final": float(info["phi"]),
                "peak_accel": float(peak_accel),
                "cap": float(s[0]),
                "res": float(s[1]),
                "qual": float(s[2]),
                "vel": float(s[3]),
                "reach": float(s[4]),
                "debt": float(s[5]),
            }
        )

    phis = np.array([r["phi_final"] for r in rows], dtype=np.float64)
    accels = np.array([r["peak_accel"] for r in rows], dtype=np.float64)
    mean_phi = float(np.mean(phis))
    sd_phi = float(np.std(phis, ddof=1))
    se_phi = sd_phi / np.sqrt(n_episodes)
    ci_low = mean_phi - 1.96 * se_phi
    ci_high = mean_phi + 1.96 * se_phi
    q25, med_phi, q75 = [float(x) for x in np.percentile(phis, [25, 50, 75])]

    summary = {
        "policy": f"uniform_random_n{n_episodes}",
        "horizon": horizon,
        "clip_max": "none" if clip_max is None else str(clip_max),
        "phi_mean": mean_phi,
        "phi_sd": sd_phi,
        "phi_ci95_low": ci_low,
        "phi_ci95_high": ci_high,
        "phi_median": med_phi,
        "phi_iqr": q75 - q25,
        "peak_accel_mean": float(np.mean(accels)),
        "cap_mean": float(np.mean([r["cap"] for r in rows])),
        "qual_mean": float(np.mean([r["qual"] for r in rows])),
        "reach_mean": float(np.mean([r["reach"] for r in rows])),
        "debt_mean": float(np.mean([r["debt"] for r in rows])),
    }
    return summary, rows


def beam_search(
    width: int = 10,
    horizon: int = 30,
    accel_lambda: float = 0.5,
    clip_max: float | None = 1e6,
    zero_B: bool = False,
    debt_cliff_kappa: float = 0.25,
) -> dict:
    """Deterministic beam search scoring states by potential Phi(s) (no learning)."""
    env = ProjectMDP(
        horizon=horizon,
        accel_lambda=accel_lambda,
        clip_max=clip_max,
        zero_B=zero_B,
        debt_cliff_kappa=debt_cliff_kappa,
    )
    env.reset()
    # Each beam item: (phi, snap, peak_accel, actions)
    beam = [(env.prev_phi, env.clone_state(), float("-inf"), [])]

    env_steps = 0
    for _ in range(horizon):
        env_steps += len(beam) * NUM_ACTIONS
        candidates: list[tuple[float, tuple, float, list[int]]] = []
        seen_states: set[bytes] = set()
        for _, snap, peak_acc, acts in beam:
            for a in range(NUM_ACTIONS):
                env.restore_state(snap)
                _, _, _, info = env.step(a)
                next_snap = env.clone_state()
                key = next_snap[0].tobytes()
                if key in seen_states:
                    continue
                seen_states.add(key)
                new_peak = max(peak_acc, info["accel_phi"])
                candidates.append((info["phi"], next_snap, new_peak, acts + [a]))
        candidates.sort(key=lambda item: item[0], reverse=True)
        beam = candidates[:width]

    best_phi, best_snap, best_peak, best_acts = beam[0]
    s = best_snap[0]
    return {
        "policy": f"beam_w{width}",
        "env_steps": env_steps,
        "horizon": horizon,
        "clip_max": "none" if clip_max is None else str(clip_max),
        "phi_final": float(best_phi),
        "peak_accel": float(best_peak),
        "cap": float(s[0]),
        "res": float(s[1]),
        "qual": float(s[2]),
        "vel": float(s[3]),
        "reach": float(s[4]),
        "debt": float(s[5]),
        "actions": ",".join(ProjectMDP.ACTION_NAMES[a] for a in best_acts),
    }


REGIMES = [
    (30, 1e6, "h30_clipped"),
    (30, None, "h30_unclipped"),
    (15, 1e6, "h15_clipped"),
    (15, None, "h15_unclipped"),
]


def run_regime(horizon: int, clip_max: float | None, tag: str, n_random: int, seed: int):
    np.seterr(over="ignore")  # unclipped states reach 1e234
    kw = dict(horizon=horizon, clip_max=clip_max)
    det = [rollout_greedy(**kw)] + [beam_search(width=w, **kw) for w in (10, 100, 1000)]
    rs, ep_rows = evaluate_random(n_episodes=n_random, seed=seed, **kw)
    for row in (*det, rs):
        row["regime"] = tag
    return det, rs, ep_rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ProjectMDP baselines.")
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent / "results")
    parser.add_argument("--random-episodes", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    det_rows: list[dict] = []
    rand_summaries: list[dict] = []
    with ProcessPoolExecutor(len(REGIMES)) as ex:
        jobs = [ex.submit(run_regime, *r, args.random_episodes, args.seed) for r in REGIMES]
        for (_, _, tag), job in zip(REGIMES, jobs):
            det, rs, ep_rows = job.result()
            det_rows += det
            rand_summaries.append(rs)
            if tag == "h30_clipped":
                with (args.out_dir / "random_episodes_h30.tsv").open("w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(ep_rows[0].keys()), delimiter="\t", lineterminator="\n")
                    w.writeheader()
                    w.writerows(ep_rows)

    with (args.out_dir / "baselines_deterministic.tsv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(det_rows[0].keys()), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(det_rows)

    with (args.out_dir / "baselines_random.tsv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rand_summaries[0].keys()), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rand_summaries)

    for r in det_rows:
        print(
            f"[{r['regime']}] {r['policy']:14s} | env_steps={r['env_steps']:6d} | phi={r['phi_final']:10.2f} "
            f"| peak_d2={r['peak_accel']:8.2f} | cap={r['cap']:.2e} qual={r['qual']:.2e} "
            f"reach={r['reach']:.2e} debt={r['debt']:.2f}"
        )
    for r in rand_summaries:
        print(
            f"[{r['regime']}] {r['policy']:14s} | mean={r['phi_mean']:8.2f} "
            f"(95% CI [{r['phi_ci95_low']:.2f}, {r['phi_ci95_high']:.2f}]) "
            f"| median={r['phi_median']:8.2f} | sd={r['phi_sd']:7.2f}"
        )


if __name__ == "__main__":
    main()
