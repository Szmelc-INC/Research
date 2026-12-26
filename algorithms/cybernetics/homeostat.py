"""Ashby's homeostat: ultrastability, a random second-order loop around a linear first-order one.

Four coupled units; a unit whose essential variable leaves its bounds steps its "uniselector"
to random new weights. With ``ultrastable=False`` the second loop is off.
"""
from __future__ import annotations

import math

import numpy as np

N_UNITS, BOUND, DAMP = 4, 1.0, 0.6
H_DT, H_T = 0.01, 300.0
ENV_CHANGES = (100.0, 200.0)
REFRACTORY = 2.0                 # uniselector cannot step again within this time


def homeostat(ultrastable: bool, seed: int = 7):
    rng = np.random.default_rng(seed)
    eye = DAMP * np.eye(N_UNITS)

    def unstable(M):
        return np.linalg.eigvals(M - eye).real.max() >= 0

    init_rng = np.random.default_rng(seed + 50)       # same start for both variants
    W = init_rng.uniform(-1, 1, (N_UNITS, N_UNITS))  # organism (uniselectors)
    while unstable(W):
        W = init_rng.uniform(-1, 1, (N_UNITS, N_UNITS))
    E = np.zeros((N_UNITS, N_UNITS))                   # environment coupling
    env_rng = np.random.default_rng(seed + 100)
    n = int(H_T / H_DT)
    x = rng.uniform(-0.1, 0.1, N_UNITS)
    xs = np.zeros((n, N_UNITS))
    maxeig = np.zeros(n)
    steps: list[tuple[float, int]] = []
    last_step = np.full(N_UNITS, -1e9)
    env_i = 0
    seen, eig = b"", 0.0
    for k in range(n):
        t = k * H_DT
        if env_i < len(ENV_CHANGES) and t >= ENV_CHANGES[env_i]:
            # the environment changes so that the *current* configuration breaks
            E = env_rng.uniform(-1, 1, (N_UNITS, N_UNITS)) * (env_rng.random((N_UNITS, N_UNITS)) < 0.3)
            while not unstable(W + E):
                E = env_rng.uniform(-1, 1, (N_UNITS, N_UNITS)) * (env_rng.random((N_UNITS, N_UNITS)) < 0.3)
            env_i += 1
        A = W + E - eye
        x = x + H_DT * (A @ x) + math.sqrt(H_DT) * 0.02 * rng.standard_normal(N_UNITS)
        x = np.clip(x, -10 * BOUND, 10 * BOUND)            # physical needle stops
        if ultrastable:
            for i in np.nonzero(np.abs(x) > BOUND)[0]:
                if t - last_step[i] >= REFRACTORY:
                    W[i] = rng.uniform(-1, 1, N_UNITS)      # uniselector step
                    last_step[i] = t
                    steps.append((round(t, 2), int(i)))
        xs[k] = x
        if k % 10 == 0 and (key := (W + E).tobytes()) != seen:   # only when the matrix changed
            seen, eig = key, np.linalg.eigvals(W + E - eye).real.max()
        maxeig[k] = eig
    t = np.arange(n) * H_DT
    # per epoch: stable at end? time from epoch start to last step in epoch
    edges = (0.0, *ENV_CHANGES, H_T)
    epochs = []
    for a, b in zip(edges[:-1], edges[1:]):
        in_ep = [s for s in steps if a <= s[0] < b]
        end_idx = int(b / H_DT) - 1
        tail = (t >= b - 20) & (t < b)
        epochs.append({
            "start": a, "uniselector_steps": len(in_ep),
            "time_to_last_step": round(in_ep[-1][0] - a, 2) if in_ep else 0.0,
            "max_re_eig_5s_after_start": round(float(maxeig[int((a + 5) / H_DT)]), 3),
            "max_re_eig_at_end": round(float(maxeig[end_idx]), 3),
            "essential_vars_in_bounds_last20s": bool(np.all(np.abs(xs[tail]) <= BOUND)),
        })
    return t, xs, maxeig, steps, epochs
