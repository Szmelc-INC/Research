"""Model collapse in its smallest form: a Gaussian refitted, generation after generation, to its own samples.

Each generation pools ``real`` fresh draws from N(0, 1) with ``n - real`` draws from the previous fit and
refits mean and variance by maximum likelihood. All variances are in units of the true variance.
"""
from __future__ import annotations

import numpy as np

SEED = 20261226


def expected_variance(n: int, real: int, generations: int) -> np.ndarray:
    """E[variance] of the fit at generations 0..generations, from the exact recursion of its moments."""
    p, q = real / n, 1 - real / n
    v, m = 1.0, 0.0                                # E[fitted variance], E[fitted mean squared]
    out = [v]
    for _ in range(generations):
        pooled = p + q * v
        v, m = (1 - 1 / n) * pooled + p * q * m, q * q * m + pooled / n
        out.append(v)
    return np.array(out)


def settled_variance(n: int, real: int) -> float:
    """Fixed point of the recursion: p (1 - d) / (p + q d) with d = 1 / (n (1 + q)); 0 without real data."""
    p, q = real / n, 1 - real / n
    d = 1 / (n * (1 + q))
    return p * (1 - d) / (p + q * d)


def simulate(n: int, real: int, generations: int, chains: int = 4000, seed: int = SEED) -> np.ndarray:
    """Fitted variance of independent chains, shape (generations + 1, chains)."""
    rng = np.random.default_rng(seed)
    mean, var = np.zeros(chains), np.ones(chains)
    out = [var]
    for _ in range(generations):
        x = rng.standard_normal((n, chains))
        x[real:] = mean + np.sqrt(var) * x[real:]
        mean, var = x.mean(axis=0), x.var(axis=0)
        out.append(var)
    return np.array(out)


def table() -> str:
    """Markdown table of the note: formula against simulation after ``8 n`` generations."""
    rows = [
        "| n | real per generation | p | formula | simulated mean ± s.e. | median | 5–95 % of chains |",
        "|---|---|---|---|---|---|---|",
    ]
    for n in (10, 30, 100):
        for real in sorted({0, 1, 2, 5, 10, n}):
            v = simulate(n, real, 8 * n, 2000)[-1]
            lo, mid, hi = np.quantile(v, (0.05, 0.5, 0.95))
            rows.append(f"| {n} | {real} | {real / n:.2f} | {expected_variance(n, real, 8 * n)[-1]:.4f} | "
                        f"{v.mean():.4f} ± {v.std(ddof=1) / len(v) ** 0.5:.4f} | {mid:.4f} | {lo:.3f}–{hi:.3f} |")
    return "\n".join(rows)


if __name__ == "__main__":
    print(table())
