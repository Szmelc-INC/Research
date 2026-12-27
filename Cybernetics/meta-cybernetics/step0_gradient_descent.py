"""
Step 0 — Baseline feedback loop: plain gradient descent on a fixed quadratic.

Concept: the simplest self-regulating algorithm. A controller (the fixed learning
rate) repeatedly corrects the state by the negative gradient (the feedback signal).
This script establishes the baseline numbers that later steps must beat.

Problem (deterministic, seeded):
    f(θ) = Σ_i a_i (θ_i − b_i)²
with log-uniform curvatures a_i ∈ [0.1, 5] so some directions are much steeper
than others — the setting where adaptive controllers later pay off.

Metrics printed:
    * starting loss
    * iterations to reach target loss (1e-6)
    * loss after a fixed budget of 500 iterations (fair cross-step comparison)
"""

import math
import random


def make_problem(seed=7, D=12):
    """Return (a, b) for the benchmark quadratic: f = Σ a_i (θ_i - b_i)^2."""
    rng = random.Random(seed)
    a = [math.exp(rng.uniform(math.log(0.1), math.log(5.0))) for _ in range(D)]
    b = [rng.uniform(-2.0, 2.0) for _ in range(D)]
    return a, b


def value(a, b, th):
    return sum(a[i] * (th[i] - b[i]) ** 2 for i in range(len(th)))


def grad(a, b, th):
    return [2.0 * a[i] * (th[i] - b[i]) for i in range(len(th))]


def run_gd(a, b, lr=0.2, max_iters=5000, target=1e-6, budget=500):
    """Plain gradient descent. Returns a metrics dict."""
    D = len(a)
    th = [0.0] * D
    start = value(a, b, th)
    loss_at_budget = None
    reached_at = None

    for it in range(1, max_iters + 1):
        g = grad(a, b, th)
        for i in range(D):
            th[i] -= lr * g[i]
        v = value(a, b, th)
        if it == budget:
            loss_at_budget = v
        if v <= target and reached_at is None:
            reached_at = it
            break

    return {
        "start": start,
        "iters_to_target": reached_at if reached_at is not None else max_iters,
        "reached": reached_at is not None,
        "loss_at_budget": loss_at_budget if loss_at_budget is not None
                          else value(a, b, th),
        "final_loss": value(a, b, th),
    }


def main():
    a, b = make_problem()
    m = run_gd(a, b)
    print("=" * 62)
    print("STEP 0  Baseline: fixed-learning-rate gradient descent")
    print("=" * 62)
    print(f"problem: D={len(a)}, curvatures in [0.1, 5] (log-uniform)")
    print(f"learning rate        : 0.2 (fixed)")
    print(f"target loss          : 1e-6")
    print(f"starting loss        : {m['start']:.6e}")
    print(f"iters to target      : {m['iters_to_target']} "
          f"(reached={m['reached']})")
    print(f"loss after 500 iters : {m['loss_at_budget']:.6e}")
    print(f"final loss           : {m['final_loss']:.6e}")
    print("-" * 62)
    # The baseline "work" measure used by all later steps:
    print(f"BASELINE work_iters  : {m['iters_to_target']}")
    print(f"BASELINE loss_500    : {m['loss_at_budget']:.6e}")


if __name__ == "__main__":
    main()
