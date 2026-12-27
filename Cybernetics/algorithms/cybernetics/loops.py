"""Basic facts about feedback loops: sensitivity, contraction, estimation, variety."""
from __future__ import annotations

from collections.abc import Callable

import numpy as np


def sensitivity(loop: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """S = 1 / (1 + L) and T = L / (1 + L) for loop-transfer values L."""
    loop = np.asarray(loop, dtype=complex)
    return 1 / (1 + loop), loop / (1 + loop)


def bode_integral(loop: Callable[[np.ndarray], np.ndarray], w_max: float = 1e7, n: int = 400_001) -> float:
    """Integral of ln|S(iw)| over w >= 0. ``loop`` must roll off at least as 1/s^2.

    Bode: the result is pi times the sum of the unstable open-loop poles (0 if there are none).
    """
    w = np.concatenate([[0.0], np.logspace(-7, np.log10(w_max), n)])
    s, _ = sensitivity(loop(1j * w))
    return float(np.trapezoid(np.log(np.abs(s)), w))


def fixed_point(g: Callable[[float], float], x0: float, tol: float = 1e-12, max_it: int = 10_000) -> tuple[float, int]:
    """Iterate x <- g(x) until it stops moving. Raises if it does not settle."""
    x = x0
    for i in range(1, max_it + 1):
        nxt = g(x)
        if abs(nxt - x) <= tol:
            return nxt, i
        x = nxt
    raise ArithmeticError(f"no fixed point within {max_it} iterations")


def kalman_steady_state(a: float, q: float, r: float) -> tuple[float, float]:
    """Steady gain and prior variance for x' = a x + w, y = x + v (var w = q, var v = r).

    Positive root of the scalar Riccati equation P = a^2 P r / (P + r) + q.
    """
    b = r * (1 - a * a) - q
    p = (-b + np.sqrt(b * b + 4 * q * r)) / 2
    return float(p / (p + r)), float(p)


def kalman_filter(ys: np.ndarray, a: float, q: float, r: float) -> tuple[np.ndarray, np.ndarray]:
    """Scalar Kalman filter from x = 0, P = q. Returns posterior means and gains."""
    x, p = 0.0, q
    means, gains = np.zeros(len(ys)), np.zeros(len(ys))
    for i, y in enumerate(ys):
        k = p / (p + r)
        x += k * (y - x)
        means[i], gains[i] = x, k
        x, p = a * x, a * a * (1 - k) * p + q
    return means, gains


def entropy(p: np.ndarray) -> float:
    """Shannon entropy in bits."""
    p = np.asarray(p, dtype=float)
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())


def variety_bound(table: np.ndarray, p_d: np.ndarray, policy: np.ndarray) -> tuple[float, float, float]:
    """H(O), H(D), H(R) for outcome ``table[d, r]`` and a regulator P(r | d) = ``policy[d, r]``.

    Ashby's law H(O) >= H(D) - H(R) needs every column of the table to have distinct outcomes:
    one fixed response must not absorb two disturbances by itself.
    """
    if any(len(set(col)) != len(col) for col in table.T):
        raise ValueError("a column repeats an outcome: the law does not apply")
    joint = p_d[:, None] * policy
    outcomes = np.array([joint[table == o].sum() for o in np.unique(table)])
    return entropy(outcomes), entropy(p_d), entropy(joint.sum(axis=0))
