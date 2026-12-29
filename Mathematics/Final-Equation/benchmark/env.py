"""ProjectMDP of the Final Equation whitepaper (rev2 §4) with switches for the ablations."""
from __future__ import annotations

import numpy as np


class ProjectMDP:
    """
    Surrogate MDP simulating non-linear project growth with cross-metric synergy matrix B.
    Metrics: [0: cap, 1: res, 2: qual, 3: vel, 4: reach, 5: debt]

    With default arguments this behaves exactly like the class in rev2 §4 (check_env.py compares them).
    That includes float32 arithmetic: feasibility tests such as `res < 0.2` flip in float64.
    Additions: clip_max=None (no 1e6 ceiling, float64 state), zero_B and debt_cliff_kappa for the
    ablations of §5.3, clone_state/restore_state for search.
    """

    ACTION_NAMES = ["BUILD_TOOL", "SHIP_CORE", "MONETIZE", "CONSOLIDATE", "QUICK_HACK"]

    def __init__(
        self,
        horizon: int = 30,
        accel_lambda: float = 0.5,
        clip_max: float | None = 1e6,
        zero_B: bool = False,
        debt_cliff_kappa: float = 0.25,
    ):
        self.horizon = horizon
        self.accel_lambda = accel_lambda
        self.clip_max = clip_max
        self.zero_B = zero_B
        self.debt_cliff_kappa = debt_cliff_kappa
        self.dtype = np.float32 if clip_max is not None else np.float64

        self.alpha = np.array([0.05, 0.60, 0.40, 0.05, 1.50, -0.10], dtype=self.dtype)

        self.B = np.zeros((6, 6), dtype=self.dtype)
        if not zero_B:
            self.B[0, 3] = 2.0   # cap x vel
            self.B[0, 1] = 1.0   # cap x res
            self.B[2, 4] = 1.8   # qual x reach
            self.B[3, 4] = 1.5   # vel x reach
            self.B[0, 2] = 1.0   # cap x qual
            self.B[4, 5] = -1.6  # reach x debt
            self.B[3, 5] = -1.3  # vel x debt
        self.reset()

    def potential(self, s: np.ndarray) -> float:
        z = np.log1p(np.maximum(s, 0.0))
        return float(np.dot(self.alpha, z) + (z @ self.B @ z) - self.debt_cliff_kappa * (s[5] ** 2.0))

    def reset(self) -> np.ndarray:
        self.s = np.array([1.0, 5.0, 2.0, 1.0, 0.5, 0.2], dtype=self.dtype)
        self.step_idx = 0
        self.prev_phi = self.potential(self.s)
        self.prev_delta_phi = 0.0
        return self._obs()

    def _obs(self) -> np.ndarray:
        z = np.log1p(self.s) / 6.0
        tel = np.array(
            [np.tanh(self.prev_delta_phi / 10.0), self.step_idx / self.horizon],
            dtype=np.float32,
        )
        return np.concatenate([z.astype(np.float32), tel])

    def clone_state(self) -> tuple[np.ndarray, int, float, float]:
        return (self.s.copy(), self.step_idx, self.prev_phi, self.prev_delta_phi)

    def restore_state(self, snap: tuple[np.ndarray, int, float, float]) -> None:
        self.s = snap[0].copy()
        self.step_idx = snap[1]
        self.prev_phi = snap[2]
        self.prev_delta_phi = snap[3]

    def step(self, action: int):
        cap, res, qual, vel, reach, debt = self.s
        penalty = 0.0
        friction = 1.0 + 0.65 * debt
        leverage = ((1.0 + 0.75 * cap) * (1.0 + 0.65 * vel)) / friction

        if action == 0:    # BUILD_TOOL
            if res < 1.8:
                penalty -= 2.0
            else:
                res -= 1.8
                cap += 1.40 * (1.0 + 0.15 * qual)
                vel += 0.80 * (1.0 + 0.20 * cap)
                debt += 0.30
        elif action == 1:  # SHIP_CORE
            if res < 1.1:
                penalty -= 2.0
            else:
                res -= 1.1
                reach += 1.00 * leverage
                cap += 0.25 * leverage
                debt += 0.55 / (1.0 + 0.25 * qual)
        elif action == 2:  # MONETIZE
            if res < 0.4:
                penalty -= 2.0
            else:
                res -= 0.4
                res += 1.45 * reach * (1.0 + 0.30 * qual) * (1.0 + 0.20 * cap) / friction
                debt += 0.20
        elif action == 3:  # CONSOLIDATE
            if res < 0.8:
                penalty -= 2.0
            else:
                res -= 0.8
                debt = max(0.0, debt * 0.22 - 0.35)
                qual += 1.10 * (1.0 + 0.15 * cap)
        elif action == 4:  # QUICK_HACK
            if res < 0.2:
                penalty -= 2.0
            else:
                res = max(0.0, res - 0.2) + 1.50
                reach += 2.20
                vel += 0.40
                debt += 1.35
                qual = max(0.1, qual - 0.50)

        debt += 0.05
        # Without the 1e6 ceiling, 1e300 only keeps the float64 state finite.
        ceiling = 1e300 if self.clip_max is None else self.clip_max
        self.s = np.clip(np.array([cap, res, qual, vel, reach, debt], dtype=self.dtype), 0.0, ceiling)
        self.step_idx += 1

        phi = self.potential(self.s)
        delta_phi = phi - self.prev_phi
        accel_phi = delta_phi - self.prev_delta_phi
        reward = (delta_phi + self.accel_lambda * accel_phi + penalty) * 0.05

        self.prev_phi = phi
        self.prev_delta_phi = delta_phi
        done = self.step_idx >= self.horizon
        return (
            self._obs(),
            float(reward),
            done,
            {"phi": phi, "delta_phi": delta_phi, "accel_phi": accel_phi, "metrics": self.s.copy()},
        )
