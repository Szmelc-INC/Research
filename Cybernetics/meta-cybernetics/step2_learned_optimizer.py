"""
Step 2 — The optimizer learns its own update rule: meta-gradient tuning.

Concept: the *optimizer's own parameters* p = (lr0, gamma) — the initial
learning rate and the adaptation strength of a sign-based gain rule (a
parametric delta-bar-delta) — are tuned by meta-gradients: we differentiate the
average post-training loss over a batch of tasks with respect to p
(finite-difference estimate) and improve p by gradient descent on that
meta-objective. "The controller tunes the controller, and the tuning itself is
learned."

Design notes (v3):
  * The meta-objective is the *median* final inner loss over tasks (robust,
    avoids a few near-zero-saturated tasks masking the rest).
  * Meta-training uses more tasks (24) and multi-start descent with momentum +
    normalized updates.
  * An inner budget T=24 sits in the "speed of convergence" regime: the
    meta-objective responds to *how fast* the optimizer descends, not just the
    converged value (which saturates near zero).
  * Evaluation: held-out mean inner loss and the fixed step-0 quadratic probe
    (iterations to target 1e-6) vs the step-0 fixed-lr baseline and vs a
    coarse hand-tuned grid search (which has a huge advantage here: it is
    evaluated on the same task family its candidates were scored on).
"""

import math
import random

# ----------------------------------------------------------------------
# Task family (identical to steps 0/1): f = Σ a_i (θ_i - b_i)^2
# ----------------------------------------------------------------------

def sample_task(rng, D=12):
    a = [math.exp(rng.uniform(math.log(0.1), math.log(5.0)))
         for _ in range(D)]
    b = [rng.uniform(-2.0, 2.0) for _ in range(D)]
    return a, b


def make_problem(seed=7, D=12):
    return sample_task(random.Random(seed), D)


def value(a, b, th):
    return sum(a[i] * (th[i] - b[i]) ** 2 for i in range(len(th)))


def grad(a, b, th):
    return [2.0 * a[i] * (th[i] - b[i]) for i in range(len(th))]


# ----------------------------------------------------------------------
# Parametric learned optimizer (inner loop)
# ----------------------------------------------------------------------

def clamp(x, lo, hi):
    return lo if x < lo else (hi if x > hi else x)


def inner_run(lr0, gamma, task, T=24, target=None):
    """
    Inner optimizer with the sign-based gain rule:

        lr_i <- lr_i * exp(gamma * sign(g_i * g_prev_i))
        θ_i  <- θ_i - lr_i * g_i

    Returns (final_loss, iterations_used). If target is given, stops early
    when loss <= target (used for the benchmark probe).
    """
    a, b = task
    D = len(a)
    th = [0.0] * D
    lr = [lr0] * D
    prev_g = [0.0] * D
    reached = None
    for t in range(1, T + 1):
        g = grad(a, b, th)
        if t > 1:
            for i in range(D):
                s = 1.0 if g[i] * prev_g[i] > 0.0 else (
                    -1.0 if g[i] * prev_g[i] < 0.0 else 0.0)
                lr[i] = clamp(lr[i] * math.exp(gamma * s), 1e-4, 2.0)
        for i in range(D):
            th[i] -= lr[i] * g[i]
        prev_g = g
        v = value(a, b, th)
        if target is not None and v <= target:
            reached = t
            break
    return (value(a, b, th), reached if reached is not None else T)


# ----------------------------------------------------------------------
# Meta-objective + meta-gradient (finite differences)
# ----------------------------------------------------------------------

def meta_losses(p, tasks, T=24):
    lr0, gamma = p
    out = []
    for t in tasks:
        out.append(inner_run(lr0, gamma, t, T=T)[0])
    return out


def meta_objective(p, tasks, T=24):
    """Robust meta-objective: median inner loss over tasks."""
    losses = sorted(meta_losses(p, tasks, T))
    n = len(losses)
    return losses[n // 2] if n % 2 == 1 else (
        0.5 * (losses[n // 2 - 1] + losses[n // 2]))


def meta_gradient(p, tasks, T=24, h_scale=1e-4):
    """Central finite-difference gradient of the meta-objective w.r.t. p."""
    g = []
    for i, pi in enumerate(p):
        h = h_scale * max(1.0, abs(pi))
        p_hi = list(p)
        p_hi[i] = pi + h
        p_lo = list(p)
        p_lo[i] = pi - h
        g.append((meta_objective(p_hi, tasks, T) -
                  meta_objective(p_lo, tasks, T)) / (2.0 * h))
    return g


def meta_train(tasks, starts, T=24, meta_steps=80, meta_lr=0.6,
               momentum=0.7, bounds=((0.005, 0.5), (0.0, 1.5))):
    """
    Multi-start meta-gradient descent with momentum. Returns the best
    (p, meta_objective) over all restarts.
    """
    best_p, best_v = None, None
    for p0 in starts:
        p = list(p0)
        v_prev = [0.0, 0.0]
        for _ in range(meta_steps):
            g = meta_gradient(p, tasks, T)
            gmax = max(1e-12, max(abs(x) for x in g))
            for i in range(len(p)):
                update = meta_lr * (g[i] / gmax) + momentum * v_prev[i]
                v_prev[i] = update
                p[i] -= update
                p[i] = clamp(p[i], bounds[i][0], bounds[i][1])
        v = meta_objective(p, tasks, T)
        if best_v is None or v < best_v:
            best_v, best_p = v, tuple(p)
    return best_p, best_v


# ----------------------------------------------------------------------
# Comparison helpers
# ----------------------------------------------------------------------

def grid_search(candidates, tasks, T=24):
    best = None
    best_p = None
    for p in candidates:
        v = meta_objective(p, tasks, T)
        if best is None or v < best:
            best = v
            best_p = p
    return best_p, best


def mean_final_loss(p, tasks, T=24):
    losses = meta_losses(p, tasks, T)
    return sum(losses) / len(losses)


def probe_iters(p, task, target=1e-6, max_iters=2000):
    """Iterations to target on the fixed step-0 benchmark."""
    _, iters = inner_run(p[0], p[1], task, T=max_iters, target=target)
    return iters if iters < max_iters else None


def main():
    D = 12

    # --- data streams (deterministic, disjoint seeds) -------------------
    meta_rng = random.Random(101)
    grid_rng = random.Random(202)
    eval_rng = random.Random(303)

    meta_tasks = [sample_task(meta_rng, D) for _ in range(24)]
    grid_tasks = [sample_task(grid_rng, D) for _ in range(16)]
    eval_tasks = [sample_task(eval_rng, D) for _ in range(32)]

    # --- hand-tuned baseline: coarse grid search ------------------------
    candidates = [(lr0, gamma)
                  for lr0 in (0.02, 0.05, 0.1, 0.2, 0.3, 0.4)
                  for gamma in (0.1, 0.3, 0.6, 1.0)]
    grid_p, grid_obj = grid_search(candidates, grid_tasks)

    # --- multi-start meta-gradient tuning -------------------------------
    starts = []
    for lr0 in (0.03, 0.1, 0.2, 0.35):
        for gamma in (0.2, 0.6):
            starts.append((lr0, gamma))
    learn_p, learn_obj_train = meta_train(meta_tasks, starts)

    # --- held-out evaluation --------------------------------------------
    grid_eval = mean_final_loss(grid_p, eval_tasks)
    learn_eval = mean_final_loss(learn_p, eval_tasks)
    fixed_eval = mean_final_loss((0.2, 0.0), eval_tasks)  # step-0 style

    # --- benchmark probe (same quadratic as steps 0/1) ------------------
    probe = make_problem()
    probe_fixed = probe_iters((0.2, 0.0), probe)
    probe_grid = probe_iters(grid_p, probe)
    probe_learn = probe_iters(learn_p, probe)

    # --- report ----------------------------------------------------------
    print("=" * 66)
    print("STEP 2  Learned optimizer: meta-gradient tuning of the gain rule")
    print("=" * 66)
    print(f"meta-tasks: {len(meta_tasks)}, grid-val tasks: {len(grid_tasks)}, "
          f"held-out tasks: {len(eval_tasks)} (D={D})")
    print("parametric rule: lr_i <- lr_i * exp(gamma*sign(g_i*g_prev_i))")
    print("inner budget T = 24; meta-objective = MEDIAN inner loss")
    print()
    print("-- hand-tuned baseline (grid search) --")
    print(f"  best grid params p = (lr0={grid_p[0]:.4f}, "
          f"gamma={grid_p[1]:.4f})")
    print(f"  grid-val median final loss: {grid_obj:.6e}")
    print()
    print("-- multi-start meta-gradient tuning --")
    print(f"  learned params p* = (lr0={learn_p[0]:.4f}, "
          f"gamma={learn_p[1]:.4f})")
    print(f"  meta-train median final loss: {learn_obj_train:.6e}")
    print()
    print("-- held-out mean final loss (32 tasks, T=24) --")
    print(f"  fixed lr (step 0 style) : {fixed_eval:.6e}")
    print(f"  grid-tuned (hand)       : {grid_eval:.6e}")
    print(f"  learned (meta-gradient) : {learn_eval:.6e}")
    print()
    print("-- benchmark probe (step-0 quadratic, target 1e-6) --")
    print(f"  step 0 fixed lr         : {probe_fixed} iters")
    print(f"  grid-tuned (hand)       : {probe_grid} iters")
    print(f"  learned (meta-gradient) : {probe_learn} iters")

    print("-" * 66)
    print(f"LEARNED p_lr0 = {learn_p[0]:.5f}")
    print(f"LEARNED p_gamma = {learn_p[1]:.5f}")
    print(f"HELDOUT_grid = {grid_eval:.6e}, HELDOUT_learn = {learn_eval:.6e}")
    print(f"PROBE_fixed = {probe_fixed}, PROBE_grid = {probe_grid}, "
          f"PROBE_learn = {probe_learn}")


if __name__ == "__main__":
    main()
