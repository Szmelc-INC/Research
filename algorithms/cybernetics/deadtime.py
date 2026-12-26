"""Dead time puts a hard ceiling on the loop gain, in continuous and in discrete time."""
from __future__ import annotations

import math

import numpy as np

from .pid import K_PLANT, TAU


def critical_gain(tau: float, k: float, delay: float) -> tuple[float, float]:
    """Ultimate P gain of K e^{-Ls}/(tau s + 1): phase crossover by bisection."""
    lo, hi = 1e-6, math.pi / delay      # phase(w) = -wL - atan(w tau) is monotone
    for _ in range(200):
        w = 0.5 * (lo + hi)
        if -w * delay - math.atan(w * tau) > -math.pi:
            lo = w
        else:
            hi = w
    w = 0.5 * (lo + hi)
    return math.sqrt(1 + (w * tau) ** 2) / k, w


def simulate_delay(kp: float, delay: float, t_end: float = 80.0, dt: float = 0.001):
    n, lag = int(t_end / dt), int(round(delay / dt))
    y = np.zeros(n)
    u_hist = np.zeros(n)
    for k in range(1, n):
        u_hist[k - 1] = kp * (1.0 - y[k - 1])
        u_del = u_hist[k - 1 - lag] if k - 1 - lag >= 0 else 0.0
        y[k] = y[k - 1] + dt / TAU * (-y[k - 1] + K_PLANT * u_del)
    t = np.arange(n) * dt
    return t, y


def envelope_ratio(t, y):
    """Peak |y - y_inf| in the last quarter divided by that in the second quarter."""
    y_inf_guess = y[-int(len(y) * 0.1):].mean()
    q = len(y) // 4
    a = np.abs(y[q:2 * q] - y_inf_guess).max()
    b = np.abs(y[3 * q:] - y_inf_guess).max()
    return float(b / a)


def discrete_gain_limit(delay: int) -> float:
    """Largest stable g of the accumulating knob x[k+1] = x[k] - g * x[k - delay].

    At the limit a pole sits on the unit circle at angle w = pi / (2 delay + 1), which gives
    g = 2 sin(w / 2) exactly; the rule of thumb pi / (2 delay + 1) is its small-angle form.
    """
    return 2 * math.sin(math.pi / (2 * (2 * delay + 1)))


def discrete_spectral_radius(g: float, delay: int) -> float:
    """Largest pole modulus of z^(D+1) - z^D + g = 0; below 1 the loop is stable."""
    coeffs = np.zeros(delay + 2)
    coeffs[0], coeffs[1] = 1.0, -1.0
    coeffs[-1] += g
    return float(np.abs(np.roots(coeffs)).max())
