"""Stability certificates and simulation for hierarchical feedback loops.

Implements:
- Exact discrete-time monodromy matrix construction for n-level cascades with
  arbitrary integer cadence ratios m_i and sensor delays d_i (in samples of
  level i-1).
- Spectral radius stability check on the full periodic monodromy matrix
  (Floquet theory; Bittanti & Colaneri 2009).
- Per-level and pairwise small-gain certificates (Zames 1966; Desoer &
  Vidyasagar 1975), including delay-adjusted 2-level Jury bound (Jury 1964).
- Time-domain simulation supporting optional actuator/integrator saturation.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import prod, sqrt

import numpy as np


@dataclass(frozen=True)
class LoopLevel:
    """Parameters for one level in an n-level feedback cascade.

    Level 0 (innermost plant/inner loop):
        x_0(k+1) = a * x_0(k) + b * z_1(k)
    Level i >= 1 (outer controller updating every M_i = prod_{j=1..i} m_j
    fast steps, holding its output z_i constant between updates):
        z_i(k_next) = a * z_i(k) + g * (r_i - y_{i-1}(k - d))

    Attributes:
        a: Discrete-time pole in. Use a = 1.0 for a pure discrete integrator
           z_{j+1} = z_j - g * y_{j-d}, or a in [0, 1) for a leaky/damped loop.
        b: Input gain (used for level 0; ignored for outer levels).
        g: Feedback gain (used for levels i >= 1; ignored for level 0).
        m: Cadence ratio relative to level i-1 (positive integer; m=1 for level 0).
        d: Sensor delay in samples of level i-1 (non-negative integer; d=0 for level 0).
        sat: Optional symmetric saturation bound S > 0 on |z_i| (None = linear).
    """

    a: float
    b: float = 1.0
    g: float = 0.0
    m: int = 1
    d: int = 0
    sat: float | None = None

    def __post_init__(self) -> None:
        if not (0.0 <= self.a <= 1.0):
            raise ValueError(f"Pole a must be in, got {self.a}")
        if self.m < 1 or int(self.m) != self.m:
            raise ValueError(f"Cadence ratio m must be a positive integer, got {self.m}")
        if self.d < 0 or int(self.d) != self.d:
            raise ValueError(f"Sensor delay d must be a non-negative integer, got {self.d}")
        if self.sat is not None and self.sat <= 0.0:
            raise ValueError(f"Saturation limit sat must be > 0, got {self.sat}")

def spectral_radius(matrix: np.ndarray) -> float:
    """Return the spectral radius max(|lambda_i|) of a square matrix."""
    arr = np.asarray(matrix, dtype=float)
    if arr.ndim != 2 or arr.shape[0] != arr.shape[1]:
        raise ValueError(f"Expected square 2D matrix, got shape {arr.shape}")
    if arr.size == 0:
        return 0.0
    eigvals = np.linalg.eigvals(arr)
    return float(np.max(np.abs(eigvals)))

def _fast_step_matrices(levels: Sequence[LoopLevel]) -> list[np.ndarray]:
    """Construct the exact lifted fast-clock state transition matrices F_t."""
    if len(levels) < 1:
        raise ValueError("At least one level (level 0) is required")

    num_outer = len(levels) - 1
    periods = [1]
    for i in range(1, len(levels)):
        periods.append(periods[-1] * levels[i].m)
    hyperperiod = periods[-1]

    idx = 1
    z_idx: dict[int, int] = {}
    hist_start: dict[int, int] = {}
    max_lag: dict[int, int] = {}

    for i in range(1, len(levels)):
        z_idx[i] = idx
        idx += 1
        lag = (levels[i].m - 1 + levels[i].d) * periods[i - 1]
        max_lag[i] = lag
        hist_start[i] = idx
        idx += lag

    dim = idx
    matrices: list[np.ndarray] = []

    for t in range(hyperperiod):
        F = np.zeros((dim, dim), dtype=float)

        # 1. Inner plant x_0(t+1) = a_0 * x_0(t) + b_0 * z_1(t)
        F[0, 0] = levels[0].a
        if num_outer >= 1:
            F[0, z_idx[1]] = levels[0].b

        # 2. Shift history buffers for each outer level i = 1..num_outer
        for i in range(1, len(levels)):
            lag = max_lag[i]
            if lag > 0:
                h0 = hist_start[i]
                src_curr = 0 if i == 1 else z_idx[i - 1]
                F[h0, src_curr] = 1.0
                for k in range(1, lag):
                    F[h0 + k, h0 + k - 1] = 1.0

        # 3. Outer controller states z_i(t+1):
        # z_i(t+1) = a_i * z_i(t) + g_i * (r_i - y_{i-1}(t - d_i))
        # where r_i = 0 for top level i == num_outer, and r_i = z_{i+1}(t) otherwise.
        for i in range(1, len(levels)):
            zi = z_idx[i]
            if (t + 1) % periods[i] == 0:
                F[zi, zi] = levels[i].a
                if i < num_outer:
                    F[zi, z_idx[i + 1]] = levels[i].g
                lag = max_lag[i]
                if lag == 0:
                    src = 0 if i == 1 else z_idx[i - 1]
                    F[zi, src] = -levels[i].g
                else:
                    F[zi, hist_start[i] + lag - 1] = -levels[i].g
            else:
                F[zi, zi] = 1.0

        matrices.append(F)

    return matrices

def build_monodromy_matrix(levels: Sequence[LoopLevel]) -> np.ndarray:
    """Build the exact full-hyperperiod monodromy matrix Phi = F_{P-1} ... F_0."""
    steps = _fast_step_matrices(levels)
    Phi = np.eye(steps[0].shape[0], dtype=float)
    for F in steps:
        Phi = F @ Phi
    return Phi

def check_exact_stability(levels: Sequence[LoopLevel], tol: float = 1e-12) -> tuple[bool, float]:
    """Check exact asymptotic stability via spectral radius of the monodromy matrix."""
    Phi = build_monodromy_matrix(levels)
    rho = spectral_radius(Phi)
    return (rho < 1.0 - tol, rho)

def level_dc_gain(level: LoopLevel, is_plant: bool = False) -> float:
    """Return the steady-state / incremental gain of a single level block.

    - For plant (level 0): ||H_0||_inf = b_0 / (1 - a_0).
    - For leaky outer controller (level i >= 1, a_i < 1): ||H_i||_inf = g_i / (1 - a_i).
    - For pure integrator outer controller (level i >= 1, a_i == 1): incremental
      integrator step gain is g_i (matches Eq. 5b: g_1 * b_0 / (1 - a_0) < 1).
    """
    if is_plant:
        if level.a >= 1.0:
            return float("inf")
        return abs(level.b) / (1.0 - level.a)
    if level.a == 1.0:
        return abs(level.g)
    return abs(level.g) / (1.0 - level.a)

def check_pairwise_small_gain(levels: Sequence[LoopLevel], tol: float = 1e-12) -> tuple[bool, float]:
    """Adjacent-pair small-gain check: max_i (gamma_{i-1} * gamma_i) < 1."""
    if len(levels) < 2:
        rho = abs(levels[0].a)
        return (rho < 1.0 - tol, rho)

    gains = [level_dc_gain(levels[0], is_plant=True)] + [
        level_dc_gain(lvl, is_plant=False) for lvl in levels[1:]
    ]
    pair_products = [gains[i - 1] * gains[i] for i in range(1, len(gains))]
    max_prod = max(pair_products)
    return (max_prod < 1.0 - tol, max_prod)

def check_level_small_gain(levels: Sequence[LoopLevel], tol: float = 1e-12) -> tuple[bool, float]:
    """Composite n-level small-gain certificate across the full ladder.

    Computes Gamma = (b_0 / (1 - a_0)) * prod_{i=1..L} gamma_i
    and certifies stability iff Gamma < 1.
    """
    if len(levels) < 2:
        rho = abs(levels[0].a)
        return (rho < 1.0 - tol, rho)

    gains = [level_dc_gain(levels[0], is_plant=True)] + [
        level_dc_gain(lvl, is_plant=False) for lvl in levels[1:]
    ]
    total_gain = prod(gains)
    return (total_gain < 1.0 - tol, total_gain)

def safe_gain_bound_delayed_2level(a: float, b: float, m: int, d: int, a_o: float = 1.0) -> float:
    """Exact maximum stable outer gain g_max for a 2-level cascade with delay d.

    Defaults to pure-integrator outer loop (a_o = 1.0), matching Eqs. (5b) and (7)-(8)
    of theory/stability-2-level.md.
    """
    if not (0.0 <= a < 1.0):
        raise ValueError(f"Inner pole a must be in [0, 1), got {a}")
    if b <= 0.0:
        raise ValueError(f"Inner gain b must be > 0, got {b}")
    if m < 1 or d < 0:
        raise ValueError(f"Require m >= 1 and d >= 0, got m={m}, d={d}")

    if d == 0 and a_o == 1.0:
        return (1.0 - a) / b

    if d == m and a_o == 1.0:
        am = a**m
        u_plus = (sqrt(am * am - 2.0 * am + 5.0) - (1.0 + am)) / 2.0
        return u_plus * (1.0 - a) / (b * (1.0 - am))

    g_hi = (1.0 - a) * (1.0 if a_o == 1.0 else (1.0 - a_o)) / b
    while check_exact_stability([LoopLevel(a=a, b=b), LoopLevel(a=a_o, g=g_hi, m=m, d=d)])[0]:
        g_hi *= 2.0
        if g_hi > 1e6:
            break
    g_lo = 0.0
    for _ in range(60):
        g_mid = 0.5 * (g_lo + g_hi)
        stable, _ = check_exact_stability([LoopLevel(a=a, b=b), LoopLevel(a=a_o, g=g_mid, m=m, d=d)])
        if stable:
            g_lo = g_mid
        else:
            g_hi = g_mid
    return g_lo

def simulate_hierarchy(
    levels: Sequence[LoopLevel],
    steps: int,
    x0: float = 1.0,
    reference: float = 0.0,
) -> dict[str, np.ndarray | bool | float]:
    """Simulate the n-level cascade in fast time, supporting nonlinear saturation."""
    if len(levels) < 1:
        raise ValueError("At least level 0 is required")
    if steps < 1:
        raise ValueError("steps must be >= 1")

    num_outer = len(levels) - 1
    periods = [1]
    for i in range(1, len(levels)):
        periods.append(periods[-1] * levels[i].m)

    max_lag = {
        i: (levels[i].m - 1 + levels[i].d) * periods[i - 1]
        for i in range(1, len(levels))
    }

    blowup_limit = 1e12
    x_hist = np.zeros(steps + 1, dtype=float)
    z_hist = np.zeros((num_outer, steps + 1), dtype=float)
    x_hist[0] = x0

    for t in range(steps):
        z1_curr = z_hist[0, t] if num_outer >= 1 else 0.0
        x_hist[t + 1] = levels[0].a * x_hist[t] + levels[0].b * z1_curr

        if abs(x_hist[t + 1]) > blowup_limit or not np.isfinite(x_hist[t + 1]):
            return {
                "x0": x_hist[: t + 2],
                "z": z_hist[:, : t + 2],
                "bounded": False,
                "converged": False,
                "max_abs_x0": float(np.max(np.abs(x_hist[: t + 2]))),
                "tail_rms_x0": float("inf"),
            }

        for i in range(1, len(levels)):
            if (t + 1) % periods[i] == 0:
                lag = max_lag[i]
                meas_idx = max(0, t - lag)
                if i == 1:
                    y_meas = x_hist[meas_idx]
                else:
                    y_meas = z_hist[i - 2, meas_idx]
                ref_i = reference if i == num_outer else z_hist[i, t]
                z_next = levels[i].a * z_hist[i - 1, t] + levels[i].g * (ref_i - y_meas)
                if levels[i].sat is not None:
                    z_next = float(np.clip(z_next, -levels[i].sat, levels[i].sat))
                z_hist[i - 1, t + 1] = z_next
            else:
                z_hist[i - 1, t + 1] = z_hist[i - 1, t]

    tail_start = max(1, (3 * steps) // 4)
    tail_rms = float(np.sqrt(np.mean(x_hist[tail_start:] ** 2)))
    max_abs = float(np.max(np.abs(x_hist)))
    return {
        "x0": x_hist,
        "z": z_hist,
        "bounded": max_abs < blowup_limit,
        "converged": max_abs < blowup_limit and tail_rms < 1e-2,
        "max_abs_x0": max_abs,
        "tail_rms_x0": tail_rms,
    }


def evaluate_grid_2level(
    a: float,
    b: float,
    gains: Iterable[float],
    ratios: Iterable[int],
    d_blocks: int = 0,
    a_o: float = 1.0,
) -> dict[str, int | float]:
    """Evaluate exact monodromy stability vs level small-gain across a 2D grid."""
    total = 0
    exact_stable_count = 0
    bound_stable_count = 0
    false_stable = 0
    false_reject = 0

    for m in ratios:
        for g in gains:
            total += 1
            lvls = [LoopLevel(a=a, b=b), LoopLevel(a=a_o, g=float(g), m=int(m), d=d_blocks)]
            ex_ok, _ = check_exact_stability(lvls)
            sg_ok, _ = check_level_small_gain(lvls)
            if ex_ok:
                exact_stable_count += 1
            if sg_ok:
                bound_stable_count += 1
            if sg_ok and not ex_ok:
                false_stable += 1
            if ex_ok and not sg_ok:
                false_reject += 1

    rejected_share = (false_reject / exact_stable_count) if exact_stable_count > 0 else 0.0
    return {
        "total": total,
        "exact_stable": exact_stable_count,
        "bound_stable": bound_stable_count,
        "false_stable": false_stable,
        "false_reject": false_reject,
        "rejected_share_of_stable": rejected_share,
    }
