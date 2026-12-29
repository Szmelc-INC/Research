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


def score(case: tuple[int, int]) -> dict[str, float]:
    """One row of the note: formula against 2000 simulated chains after ``8 n`` generations."""
    n, real = case
    v = simulate(n, real, 8 * n, 2000)[-1]
    lo, mid, hi = np.quantile(v, (0.05, 0.5, 0.95))
    return {"n": n, "real": real, "formula": float(expected_variance(n, real, 8 * n)[-1]), "mean": float(v.mean()),
            "se": float(v.std(ddof=1) / len(v) ** 0.5), "median": float(mid), "q05": float(lo), "q95": float(hi)}


if __name__ == "__main__":
    import json
    from concurrent.futures import ProcessPoolExecutor
    from pathlib import Path

    cases = [(n, real) for n in (10, 30, 100) for real in sorted({0, 1, 2, 5, 10, n})]
    with ProcessPoolExecutor(4) as pool:                 # every case seeds its own generator
        rows = list(pool.map(score, cases))
    out = Path(__file__).resolve().parent / "results" / "collapse.json"
    out.write_text(json.dumps({"rows": rows}, indent=1) + "\n")
    print(f"wrote {out}; make build puts it into the note")
