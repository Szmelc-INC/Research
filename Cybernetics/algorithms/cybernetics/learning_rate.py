"""The learning rate as a regulated variable: gradient descent with a loop around its gain.

Rules: ``fixed``, ``hd-slow`` / ``hd-fast`` (cosine-normalised hypergradient) and ``bold-driver``
(loss feedback with asymmetric gains). Test problem: L2-regularised logistic regression.
"""
from __future__ import annotations

import numpy as np

N, D, REG = 2000, 10, 1e-2
MAX_IT, TARGET_GAP, FLOOR = 3000, 1e-6, 1e-13
BETA = {"hd-slow": 0.01, "hd-fast": 0.1}


def make_problem(seed: int = 3):
    rng = np.random.default_rng(seed)
    scales = np.logspace(0, 1, D)                    # feature scales 1 .. 10
    X = rng.standard_normal((N, D)) * scales
    w_true = rng.standard_normal(D) / scales
    p = 1 / (1 + np.exp(-(X @ w_true)))
    y = (rng.random(N) < p).astype(float)            # noisy labels: non-separable
    return X, y


def loss_grad(w, X, y):
    z = X @ w
    # log(1 + e^z) - y z, numerically stable
    loss = np.mean(np.logaddexp(0.0, z) - y * z) + 0.5 * REG * w @ w
    s = 1 / (1 + np.exp(-z))
    grad = X.T @ (s - y) / len(y) + REG * w
    return float(loss), grad


def hessian(w, X):
    s = 1 / (1 + np.exp(-(X @ w)))
    return (X * (s * (1 - s))[:, None]).T @ X / len(X) + REG * np.eye(X.shape[1])


def newton_opt(X, y, iters: int = 50):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        _, g = loss_grad(w, X, y)
        w -= np.linalg.solve(hessian(w, X), g)
    return w


def run(X, y, l_star, rule: str, eta0: float):
    w = np.zeros(X.shape[1])
    loss, g = loss_grad(w, X, y)
    eta, g_prev = eta0, None
    gaps, etas = [], []
    reached = None
    for it in range(MAX_IT):
        gap = loss - l_star
        gaps.append(gap)
        etas.append(eta)
        if reached is None and gap <= TARGET_GAP:
            reached = it
        if not np.isfinite(loss) or gap > 1e6 or gap <= FLOOR:
            break
        if rule in BETA and g_prev is not None:
            cos = g @ g_prev / (np.linalg.norm(g) * np.linalg.norm(g_prev) + 1e-300)
            eta *= 1 + BETA[rule] * cos
        w_new = w - eta * g
        loss_new, g_new = loss_grad(w_new, X, y)
        if rule == "bold-driver":
            if loss_new <= loss:
                eta *= 1.1
            else:
                eta *= 0.5
                continue                              # reject the step
        g_prev = g
        w, loss, g = w_new, loss_new, g_new
    return np.array(gaps), np.array(etas), reached
