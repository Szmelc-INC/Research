"""
Step 1 — The controller tunes its own controller: delta-bar-delta.

Concept: the controller parameter is the learning rate per coordinate. Instead of a
fixed scalar, we add a *second-level controller* (the per-coordinate gain update)
that adjusts the learning rates from the feedback it observes:
when the sign of the gradient for a coordinate is stable, increase that coordinate's
learning rate; when it oscillates, decrease it. This is a classic "controller that
tunes the controller" design from 1980s learning-rate adaptation (Jacobs 1988),
implemented from first principles, with no external libraries.

This should beat the baseline in iterations to target on the same problem.
"""

import math
import random


def make_problem(seed=7, D=12):
    """Same benchmark as step 0: f = Σ a_i (θ_i - b_i)^2."""
    rng = random.Random(seed)
    a = [math.exp(rng.uniform(math.log(0.1), math.log(5.0))) for _ in range(D)]
    b = [rng.uniform(-2.0, 2.0) for _ in range(D)]
    return a, b


def value(a, b, th):
    return sum(a[i] * (th[i] - b[i]) ** 2 for i in range(len(th)))


def grad(a, b, th):
    return [2.0 * a[i] * (th[i] - b[i]) for i in range(len(th))]


def run_dbd(a, b, lr0=0.05, inc=1.05, dec=0.5, max_iters=5000,
            target=1e-6, budget=500):
    """
    Delta-bar-delta: per-coordinate learning rates.

    lr0 : initial learning rate for every coordinate
    inc  : multiplicative increase when consecutive gradient signs agree
    dec  : multiplicative decrease when the sign flips
    """
    D = len(a)
    th = [0.0] * D
    lrs = [lr0] * D
    prev_g = [0.0] * D
    start = value(a, b, th)
    loss_at_budget = None
    reached_at = None

    for it in range(1, max_iters + 1):
        g = grad(a, b, th)
        # Second-level controller: update per-coordinate learning rates from
        # the sign pattern of the gradient (feedback about the feedback).
        for i in range(D):
            if it > 1:
                if g[i] * prev_g[i] > 0:
                    lrs[i] *= inc          # stable descent -> speed up
                elif g[i] * prev_g[i] < 0:
                    lrs[i] *= dec          # oscillation -> slow down
            prev_g[i] = g[i]
        for i in range(D):
            th[i] -= lrs[i] * g[i]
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
    m = run_dbd(a, b)
    print("=" * 62)
    print("STEP 1  Controller tunes controller: delta-bar-delta")
    print("=" * 62)
    print(f"problem: same as step 0 (D={len(a)})")
    print(f"initial per-coordinate lr: 0.05, inc={1.05}, dec={0.5}")
    print(f"starting loss        : {m['start']:.6e}")
    print(f"iters to target      : {m['iters_to_target']} "
          f"(reached={m['reached']})")
    print(f"loss after 500 iters : {m['loss_at_budget']:.6e}")
    print(f"final loss           : {m['final_loss']:.6e}")
    print("-" * 62)
    # Gauge against the step-0 baseline:
    baseline_iters = 139
    baseline_loss500 = 9.291293e-07
    speedup = baseline_iters / m["iters_to_target"]
    print(f"BASELINE iters      : {baseline_iters}")
    print(f"THIS iters          : {m['iters_to_target']} "
          f"(speedup vs baseline: {speedup:.2f}x)")
    print(f"BASELINE loss_500    : {baseline_loss500:.6e}")
    print(f"THIS loss_500        : {m['loss_at_budget']:.6e}")


if __name__ == "__main__":
    main()
