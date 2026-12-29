"""The computable, cybernetic part of the Final Equation catalogue (Research/Mathematics/Final-Equation).

Numbers in the docstrings are the catalogue's equation numbers. Constants default to the
catalogue's reference implementation (section 3.1). Where the catalogue corrects itself
(its Table 28.1), the corrected form is implemented.
"""
from __future__ import annotations

import math

import numpy as np

METRICS = ("cap", "res", "qual", "vel", "reach", "debt")
CAP, RES, QUAL, VEL, REACH, DEBT = range(6)
ALPHA = np.array([0.05, 0.60, 0.40, 0.05, 1.50, -0.10])
B = np.zeros((6, 6))
B[CAP, VEL], B[CAP, RES], B[QUAL, REACH], B[VEL, REACH], B[CAP, QUAL] = 2.0, 1.0, 1.8, 1.5, 1.0
B[REACH, DEBT], B[VEL, DEBT] = -1.6, -1.3
B_SYM = (B + B.T) / 2
KAPPA, P_CLIFF, C_DEBT = 0.25, 2.0, 0.65
PRODUCTIVE = (CAP, RES, QUAL, VEL, REACH)


# ------------------------------------------------- potential and its differences ----
def compress(s: np.ndarray) -> np.ndarray:
    """Eq. 3: z = ln(1 + s)."""
    return np.log1p(np.maximum(s, 0.0))


def potential(s: np.ndarray) -> float:
    """Eq. 4: linear preference + pairwise synergy - debt cliff."""
    z = compress(s)
    return float(ALPHA @ z + z @ B @ z - KAPPA * s[DEBT] ** P_CLIFF)


def debt_cliff(s: np.ndarray) -> float:
    """Eq. 7: the debt above which more reach lowers the potential."""
    z = compress(s)
    gain = ALPHA[REACH] + 2 * sum(B_SYM[REACH, j] * z[j] for j in range(6) if j != DEBT)
    return math.exp(gain / (2 * abs(B_SYM[REACH, DEBT]))) - 1


def by_parts(seq: np.ndarray, gamma: float) -> tuple[float, float]:
    """Eqs. 6 and 24: both sides of the discounted summation by parts for seq[0..H].

    Left: sum gamma^(t-1) (seq[t] - seq[t-1]). Right: the terminal value, the initial value and a
    (1 - gamma)-weighted sum. Velocity in gives Eq. 6, acceleration in gives Eq. 24.
    """
    seq = np.asarray(seq, dtype=float)
    h = len(seq) - 1
    w = gamma ** np.arange(h)                        # gamma^(t-1) for t = 1..H
    left = w @ np.diff(seq)
    right = w[-1] * seq[h] - seq[0] + (1 - gamma) * (w[:-1] @ seq[1:h])
    return float(left), float(right)


def jerk(phi: np.ndarray) -> np.ndarray:
    """Eq. 22: third backward difference of the potential."""
    phi = np.asarray(phi, dtype=float)
    return phi[3:] - 3 * phi[2:-1] + 3 * phi[1:-2] - phi[:-3]


def safety_margin(debt: float, debt_max: float, qual: float, qual_min: float, opt: float, opt_min: float) -> float:
    """Eq. 21: total violation of the three floors; 0 means safe."""
    return max(0.0, debt - debt_max) + max(0.0, qual_min - qual) + max(0.0, opt_min - opt)


# --------------------------------------------------------- growth, phases, bursts ----
def productive_block() -> np.ndarray:
    """The symmetrised coupling restricted to the productive metrics, P B P^T in Eq. 95."""
    return B_SYM[np.ix_(PRODUCTIVE, PRODUCTIVE)]


def control_parameter(debt: float, c_debt: float = C_DEBT) -> float:
    """Eq. 36 as relabelled by Eq. 95: productive coupling over debt friction."""
    return float(np.abs(np.linalg.eigvalsh(productive_block())).max() / (1 + c_debt * debt))


def lyapunov_exponent(mats: list[np.ndarray], n: int, seed: int = 0) -> float:
    """Eq. 34: average log growth of a perturbation under the cyclic product of ``mats``."""
    v = np.random.default_rng(seed).standard_normal(mats[0].shape[0])
    v /= np.linalg.norm(v)
    total = 0.0
    for i in range(n):
        v = mats[i % len(mats)] @ v
        norm = float(np.linalg.norm(v))
        if norm == 0.0:
            return -math.inf
        total += math.log(norm)
        v /= norm
    return total / n


def landau(m: float, eta: float, a: float = 1.0, u: float = 1.0) -> float:
    """Eq. 95: F(m) = a (1 - eta) / 2 m^2 + u / 4 m^4."""
    return a * (1 - eta) / 2 * m**2 + u / 4 * m**4


def landau_curvature(m: float, eta: float, a: float = 1.0, u: float = 1.0) -> float:
    """Second derivative of Eq. 95 in m."""
    return a * (1 - eta) + 3 * u * m**2


def landau_minimum(eta: float, a: float = 1.0, u: float = 1.0) -> float:
    """Stable branch of Eq. 95: 0 up to eta = 1, then sqrt(a (eta - 1) / u)."""
    return math.sqrt(max(0.0, a * (eta - 1) / u))


def avalanche_pmf(size: np.ndarray, eta: float) -> np.ndarray:
    """Eq. 97 made concrete: burst sizes of a branching process with Poisson(eta) offspring (Borel law)."""
    s = np.asarray(size, dtype=float)
    log_fact = np.array([math.lgamma(x + 1) for x in s])
    return np.exp(-eta * s + (s - 1) * np.log(eta * s) - log_fact)


def avalanche_cutoff(eta: float) -> float:
    """Exponential cutoff of the Borel law, 1 / (eta - 1 - ln eta), close to 2 / (1 - eta)^2 near 1."""
    return 1 / (eta - 1 - math.log(eta))


# --------------------------------------------- choosing, betting, paying, auditing ----
def gibbs(payoff: np.ndarray, temperature: float) -> np.ndarray:
    """Eq. 86: strategy mixture exp(payoff / T) / Z."""
    x = np.asarray(payoff, dtype=float) / temperature
    x = np.exp(x - x.max())
    return x / x.sum()


def nats(p: np.ndarray) -> float:
    """Shannon entropy in nats."""
    p = p[p > 0]
    return float(-(p * np.log(p)).sum())


def regulate_temperature(payoff: np.ndarray, target: float, rate: float = 0.5, steps: int = 500) -> tuple[float, float]:
    """Eq. 86, the dual loop: lambda <- lambda exp(rate (H - target)). Returns temperature and entropy.

    Entropy runs from ln(number of tied best payoffs) at T = 0 to ln n at infinite T; a target outside is refused.
    """
    payoff = np.asarray(payoff, dtype=float)
    low, high = math.log((payoff == payoff.max()).sum()), math.log(len(payoff))
    if not low < target < high:
        raise ValueError(f"entropy target {target} is outside the reachable range ({low:.4f}, {high:.4f})")
    lam = 1.0
    for _ in range(steps):
        lam *= math.exp(rate * (nats(gibbs(payoff, 1 / lam)) - target))
    entropy = nats(gibbs(payoff, 1 / lam))
    if not abs(entropy - target) <= 1e-6:
        raise ArithmeticError(f"no convergence after {steps} steps: entropy {entropy}, target {target}")
    return 1 / lam, entropy


def entropy_production(forward: np.ndarray, reverse: np.ndarray) -> tuple[float, float]:
    """Eq. 89: Sigma = KL(P_F || P_R), and the fluctuation average <exp(-sigma)>, which must be 1."""
    ratio = np.log(forward / reverse)
    return float(forward @ ratio), float(forward @ np.exp(-ratio))


def e_process(residual: np.ndarray, stake: float, bound: float) -> np.ndarray:
    """Eq. 90: wealth W_n of the audit; an alarm is W_n >= 1 / alpha.

    Ville's bound needs two things the catalogue leaves implicit: every factor stays non-negative
    and the honest residual has mean <= 0. So the residual must be bounded by ``bound``, have its
    expected dissipation already subtracted, and be staked with 0 <= stake <= 1 / bound.
    """
    residual = np.asarray(residual, dtype=float)
    if not 0 <= stake <= 1 / bound:
        raise ValueError("stake must lie in [0, 1 / bound]")
    if np.abs(residual).max() > bound:
        raise ValueError("residual exceeds its bound")
    return np.cumprod(1 + stake * residual, axis=-1)


def kelly(p: float, odds: float) -> float:
    """Eq. 108 for a bet that wins ``odds`` with probability p and loses the stake otherwise."""
    return max(0.0, p - (1 - p) / odds)


def growth_rate(f: float, p: float, odds: float) -> float:
    """Time-average log growth when the fraction f of the capital is staked each round."""
    return p * math.log1p(f * odds) + (1 - p) * math.log1p(-f)


def reflexive_map(theta: float, eps: float, leverage: float) -> float:
    """Eq. 28 test case: best response of J(x; theta) = -x^2 / 2 + leverage * b(theta) * x.

    The self-coupling b(theta) = eps (1 + sin(theta - c)), c = leverage * eps, is >= 0, so it is a
    1x1 case of B_self = U U^T (Eq. 26), and |db/dtheta| <= eps. Yet the slope of this map is up to
    leverage * eps, and that is the number that must stay below 1. theta = c is always a fixed point.
    """
    c = leverage * eps
    return leverage * eps * (1 + math.sin(theta - c))
