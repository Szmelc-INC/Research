#!/usr/bin/env python3
"""
Step 4 — Self-modifying objective: the machine tunes its own regularization term.

Concept: here the *objective itself* becomes the controlled object. We fit
ridge regression whose objective is

    J_λ(w) = ||Xw − y||²/n + λ·||w||²

and the algorithm adjusts its own λ using feedback about how well the resulting
solution generalizes (held-out validation loss). The validation loss V(λ) is the
meta-objective; a finite-difference meta-gradient (w.r.t. log λ) tells the
system which way to change its own cost function so that its inductive bias
encodes the structure of the task family. The loss that drives learning is
itself learned.

Key robustness choices:
  * each task uses a large validation split (n_val=100) so the per-task V(λ)
    is smooth and the finite-difference meta-gradient is reliable;
  * meta-gradients are averaged over 60 tasks per step, descending slowly in
    log-space for 120 steps;
  * the meta-objective is evaluated on the full meta-task set (not one batch)
    before/after training;
  * held-out comparison on 400 fresh tasks: λ=0 (no self-modification),
    hand-tuned grid λ, and the meta-learned λ*.

Only the standard library is used (ridge via Gaussian elimination on the
normal equations). Results are reproducible (fixed seeds).
"""

import math
import random


# ----------------------------------------------------------------------
# Small dense linear algebra (stdlib only)
# ----------------------------------------------------------------------

def solve_ridge(G, c, lam):
    """Solve (G + λI)w = c by Gaussian elimination with partial pivoting.

    G is the d×d normalized Gram matrix XᵀX/n, c = Xᵀy/n.
    """
    n = len(c)
    M = []
    for i in range(n):
        row = G[i][:] + [c[i]]
        row[i] += lam
        M.append(row)
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-12:
            return [0.0] * n          # numerically singular -> zero solution
        if piv != col:
            M[col], M[piv] = M[piv], M[col]
        pv = M[col][col]
        for r in range(col + 1, n):
            factor = M[r][col] / pv
            if factor == 0.0:
                continue
            for cc in range(col, n + 1):
                M[r][cc] -= factor * M[col][cc]
    w = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = M[r][n]
        for cc in range(r + 1, n):
            s -= M[r][cc] * w[cc]
        w[r] = s / M[r][r]
    return w


# ----------------------------------------------------------------------
# Task family: linear regression with hidden true weights
# ----------------------------------------------------------------------

def sample_task(rng, d=8, n_train=15, n_val=100,
               sigma_w=1.0, sigma_noise=0.3):
    """
    Draw one regression task:
      * true weights w* ~ N(0, σ_w² I)
      * training set X (n_train×d), y = Xw* + N(0, σ_noise²)
      * validation set used by the meta-objective
    Returns precomputed (G, c, Xva, yva).
    """
    w_star = [rng.gauss(0.0, sigma_w) for _ in range(d)]

    Xtr = [[rng.gauss(0.0, 1.0) for _ in range(d)] for _ in range(n_train)]
    ytr = [sum(Xtr[i][j] * w_star[j] for j in range(d))
           + rng.gauss(0.0, sigma_noise) for i in range(n_train)]

    Xva = [[rng.gauss(0.0, 1.0) for _ in range(d)] for _ in range(n_val)]
    yva = [sum(Xva[i][j] * w_star[j] for j in range(d))
           + rng.gauss(0.0, sigma_noise) for i in range(n_val)]

    G = [[sum(Xtr[k][i] * Xtr[k][j] for k in range(n_train)) / n_train
          for j in range(d)] for i in range(d)]
    c = [sum(Xtr[k][i] * ytr[k] for k in range(n_train)) / n_train
         for i in range(d)]
    return G, c, Xva, yva


# ----------------------------------------------------------------------
# Objective values
# ----------------------------------------------------------------------

def val_loss(task, lam):
    """Validation loss produced by the ridge solution at regularization λ."""
    G, c, Xva, yva = task
    w = solve_ridge(G, c, lam)
    nv = len(yva)
    s = 0.0
    for i in range(nv):
        pred = sum(Xva[i][j] * w[j] for j in range(len(w)))
        s += (pred - yva[i]) ** 2
    return s / nv


def mean_val_loss(lam, tasks):
    return sum(val_loss(t, lam) for t in tasks) / len(tasks)


def meta_grad_loglam(lam, tasks, h=0.08):
    """
    Finite-difference meta-gradient dV/d(log λ) (central difference), where
    V is the mean validation loss over the task batch.
    """
    v_lo = mean_val_loss(lam * math.exp(-h), tasks)
    v_hi = mean_val_loss(lam * math.exp(h), tasks)
    return (v_hi - v_lo) / (2.0 * h)


def meta_train(tasks, lam0=1.0, steps=120, meta_lr=0.35, batch=60,
               bounds=(1e-6, 100.0), seed=17):
    """
    Move λ along the meta-gradient (minimize validation loss). The objective's
    own coefficient is adapted by feedback: the machine modifies its own cost
    function.
    """
    rng = random.Random(seed)
    lam = lam0
    trace = [lam]
    first = mean_val_loss(lam, tasks)
    for _ in range(steps):
        sub = rng.sample(tasks, k=min(batch, len(tasks)))
        g = meta_grad_loglam(lam, sub)
        loglam = math.log(lam) - meta_lr * g
        lam = min(bounds[1], max(bounds[0], math.exp(loglam)))
        trace.append(lam)
    last = mean_val_loss(lam, tasks)
    return lam, first, last, trace


def grid_best(candidates, tasks):
    best, best_lam = None, None
    for lam in candidates:
        v = mean_val_loss(lam, tasks)
        if best is None or v < best:
            best, best_lam = v, lam
    return best_lam, best


def main():
    d, n_train, n_val = 8, 15, 100

    # deterministic, disjoint streams
    train_rng = random.Random(41)
    grid_rng = random.Random(42)
    eval_rng = random.Random(43)

    meta_tasks = [sample_task(train_rng, d, n_train, n_val) for _ in range(250)]
    grid_tasks = [sample_task(grid_rng, d, n_train, n_val) for _ in range(120)]
    held_out = [sample_task(eval_rng, d, n_train, n_val) for _ in range(400)]

    # --- baselines -------------------------------------------------------
    v_zero = mean_val_loss(0.0, held_out)

    candidates = [1e-5, 1e-4, 1e-3, 3e-3, 0.01, 0.03, 0.1,
                  0.3, 1.0, 3.0, 10.0, 100.0]
    lam_grid, v_grid_val = grid_best(candidates, grid_tasks)
    v_grid = mean_val_loss(lam_grid, held_out)

    # --- self-modifying objective (meta-gradient tuning of λ) -----------
    lam_star, first, last, trace = meta_train(meta_tasks)
    v_learned = mean_val_loss(lam_star, held_out)

    # --- report ------------------------------------------------------------
    print("=" * 70)
    print("STEP 4  Self-modifying objective: meta-gradient-tuned λ")
    print("=" * 70)
    print(f"ridge regression, d={d}, n_train={n_train}, n_val={n_val}")
    print(f"meta-tasks: {len(meta_tasks)}, grid-val tasks: {len(grid_tasks)}, "
          f"held-out tasks: {len(held_out)}")
    print(f"meta-objective = mean validation loss over task batch")
    print()
    print("-- self-modification trace (log-space gradient descent) --")
    print(f"  meta-objective at start: {first:.6e}, at end: {last:.6e}")
    print(f"  λ: 1.0 -> {lam_star:.5f}  (learned λ*)")
    print(f"  λ trajectory (first 8): "
          f"{', '.join(f'{x:.4f}' for x in trace[:8])} ...")
    print()
    print("-- held-out mean validation loss (400 tasks) --")
    print(f"  λ = 0 (no regularization) : {v_zero:.6e}")
    print(f"  λ = hand-tuned grid {lam_grid:g} : {v_grid:.6e}")
    print(f"  λ = learned λ* {lam_star:.5f} : {v_learned:.6e}")
    if v_zero > 0:
        print(f"  improvement over λ=0: "
              f"{(v_zero - v_learned)/v_zero*100.0:+.2f}%")
    if v_grid > 0:
        print(f"  improvement over hand grid: "
              f"{(v_grid - v_learned)/v_grid*100.0:+.2f}%")
    print(f"  λ* vs grid λ: ratio {lam_star/max(lam_grid,1e-30):.2f}x")

    print("-" * 70)
    print(f"LEARNED_LAMBDA = {lam_star:.6f}")
    print(f"HELDOUT_zero = {v_zero:.8e}, grid = {v_grid:.8e}, "
          f"learned = {v_learned:.8e}")
    print(f"META_obj_first = {first:.8e}, last = {last:.8e}")


if __name__ == "__main__":
    main()
