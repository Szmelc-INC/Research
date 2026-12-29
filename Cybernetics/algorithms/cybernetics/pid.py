"""P, PI and PID control of a two-lag plant with load disturbance, noise and saturation.

The controller has the two parts every real PID needs: a filtered derivative on the
measurement (no setpoint kick) and conditional integration (anti-windup).
"""
from __future__ import annotations

import numpy as np

TAU, K_PLANT = 5.0, 2.0          # main lag and DC gain
TAU2 = 1.0                       # A uses a second lag: tau2*y' = -y + z
U_MAX = 5.0                      # actuator saturation |u| <= U_MAX
DT, T_END = 0.01, 60.0
T_DIST, D_STEP = 30.0, -0.5      # load disturbance d(t) = D_STEP for t >= T_DIST
NOISE = 0.005                    # measurement noise (std)


def simulate_pid(kp: float, ki: float, kd: float, seed: int = 1, n_filter: float = 10.0,
                 u_max: float = U_MAX, anti_windup: bool = True):
    """Euler simulation of a PID loop with derivative filter and anti-windup (switchable, to show what it does)."""
    rng = np.random.default_rng(seed)
    n = int(T_END / DT)
    t = np.arange(n) * DT
    y = np.zeros(n)
    z = 0.0                      # output of the first lag
    u_log = np.zeros(n)
    integ = 0.0
    d_state = 0.0                # filtered derivative of the measurement
    y_meas_prev = 0.0
    r = 1.0
    for k in range(1, n):
        y_meas = y[k - 1] + NOISE * rng.standard_normal()
        e = r - y_meas
        # derivative on measurement (no setpoint kick), first-order filtered
        raw_d = -(y_meas - y_meas_prev) / DT
        d_state += DT * n_filter * (raw_d - d_state)
        y_meas_prev = y_meas
        u_unsat = kp * e + ki * integ + kd * d_state
        u = max(-u_max, min(u_max, u_unsat))
        # conditional integration (anti-windup): freeze the integrator while
        # saturated in the direction that would wind it up further
        if not anti_windup or u == u_unsat or (u_unsat > u_max and e < 0) or (u_unsat < -u_max and e > 0):
            integ += e * DT
        dist = D_STEP if t[k] >= T_DIST else 0.0
        z += DT / TAU * (-z + K_PLANT * (u + dist))
        y[k] = y[k - 1] + DT / TAU2 * (-y[k - 1] + z)
        u_log[k] = u
    return t, y, u_log


def step_metrics(t, y, r=1.0, band=0.02):
    pre = t < T_DIST
    yp, tp = y[pre], t[pre]
    overshoot = max(0.0, (yp.max() - r) / r) * 100
    outside = np.nonzero(np.abs(yp - r) > band * r)[0]
    if not len(outside):
        settle = 0.0
    elif outside[-1] + 1 < len(tp):
        settle = round(float(tp[outside[-1] + 1]), 2)
    else:
        settle = None            # never enters the band (e.g. P control offset)
    e_pre = float(r - y[(t > T_DIST - 5) & (t < T_DIST)].mean())
    e_post = float(r - y[t > T_END - 5].mean())
    return {"overshoot_pct": round(float(overshoot), 2), "settling_s": settle,
            "e_ss_before_dist": round(e_pre, 4), "e_ss_after_dist": round(e_post, 4)}


def p_offset(kp: float, k: float = K_PLANT, d: float = 0.0, r: float = 1.0) -> float:
    """Steady-state error of pure P control: e = (r - K d) / (1 + K Kp)."""
    return (r - k * d) / (1 + k * kp)
