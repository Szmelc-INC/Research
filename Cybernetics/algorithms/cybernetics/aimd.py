"""Additive-increase / multiplicative-decrease and its three siblings (Chiu & Jain)."""
from __future__ import annotations

import numpy as np

C, STEPS, X0 = 100.0, 600, (80.0, 5.0)

LAWS = {  # (increase, decrease) applied to the rate vector x
    "AIMD": (lambda x: x + 1.0, lambda x: x * 0.5),
    "AIAD": (lambda x: x + 1.0, lambda x: np.maximum(x - 2.0, 0.0)),
    "MIMD": (lambda x: x * 1.05, lambda x: x * 0.5),
    "MIAD": (lambda x: x * 1.05, lambda x: np.maximum(x - 2.0, 0.0)),
}


def jain(x: np.ndarray) -> float:
    return float(x.sum() ** 2 / (len(x) * (x ** 2).sum()))


def simulate(law: str) -> np.ndarray:
    inc, dec = LAWS[law]
    x = np.array(X0)
    out = np.zeros((STEPS, len(x)))
    for t in range(STEPS):
        out[t] = x
        x = dec(x) if x.sum() > C else inc(x)      # binary feedback y(t) = [sum x > C]
    return out
