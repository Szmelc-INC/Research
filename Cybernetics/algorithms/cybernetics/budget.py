"""The budget governor of the autopilot: planner, guard, and a closed-loop simulation.

``plan`` and ``guard`` port the decision rules of Szmelc-INC/Agentic-101 at 5b41971
(internal/budget/plan/plan.go and internal/autopilot/engine.go); see loops/budget-planner.md.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Consts:
    """Planner constants (defaults of plan.go)."""

    ratio: float = 0.20      # share of the weekly allowance one full 5h window costs
    duty: float = 0.5        # share of the remaining hours with sessions running
    nmax: int = 8            # agent ceiling
    b5: float = 0.0043       # 5h burn per agent and minute
    check: float = 15.0      # minutes between checkpoints
    spawn5: float = 0.80
    pause5: float = 0.89
    stop7: float = 0.90


@dataclass(frozen=True)
class Plan:
    tier: str
    agents: int
    pressure: float
    intensity: float


def plan(u5: float, min_to_5h: float, u7: float, h_to_7d: float, c: Consts | None = None, live: bool = True) -> Plan:
    """How many agents to run now. u5 and u7 are the used shares (0..1) of the two windows."""
    c = c or Consts()
    t7, t5 = max(h_to_7d, 0.1), max(min_to_5h, 0.0)
    pressure = (1 - u7) / (c.ratio * t7 / 5)
    intensity = pressure / c.duty
    n7 = max(1, min(c.nmax, math.ceil(intensity * c.nmax)))
    n5 = max(0, math.floor((c.pause5 - u5) / (c.b5 * max(1.0, min(c.check, t5)))))
    n = min(n7, n5)
    tier = "MAX" if intensity >= 1 else "HIGH" if intensity >= 0.6 else "NORMAL" if intensity >= 0.3 else "SLOW"
    if not live:
        n = min(n, 1)
        tier = "NORMAL" if tier in ("MAX", "HIGH") else tier
    if u7 >= c.stop7:
        tier, n = "LEAN", 0
    if u5 >= c.spawn5:
        n = 0
    if u5 >= c.pause5:
        tier = "PAUSE"
    return Plan(tier, n, pressure, intensity)


@dataclass(frozen=True)
class Limits:
    """Guard thresholds of the autopilot (other numbers than the planner's cutoffs)."""

    hold5: float = 0.97
    kill5: float = 0.99
    hold7: float = 0.985
    kill7: float = 0.993
    resume_below5: float = 0.5


def guard(u5: float, u7: float, held: bool, lim: Limits | None = None) -> tuple[str, bool]:
    """One guard decision, regular phase only (no trickle worker). Returns (action, held).

    ``run`` allows work, ``hold`` lets workers only checkpoint, ``kill`` stops them. Hysteresis:
    once held, work resumes only below ``resume_below5``, which only a window reset can cause.
    """
    lim = lim or Limits()
    if u5 >= lim.kill5 or u7 >= lim.kill7:
        return "kill", True
    if u5 >= lim.hold5 or u7 >= lim.hold7:
        return "hold", True
    if held and u5 >= lim.resume_below5:
        return "hold", True
    return "run", False


def simulate(burn: Callable[[float], float], hours: float = 168.0, u7: float = 0.0, c: Consts | None = None,
             work: Callable[[float], bool] = lambda t: True) -> list[tuple[float, float, float, int]]:
    """Closed loop: every ``check`` minutes the planner resizes the pool, which then burns allowance.

    ``burn(t)`` is the true 5h burn per agent and minute at hour t; the planner only knows ``c.b5``.
    ``work(t)`` says whether anybody runs agents at hour t. Rows: (hour, u5, u7, agents).
    """
    c = c or Consts()
    rows, u5, steps = [], 0.0, round(hours * 60 / c.check)
    for k in range(steps):
        minute = k * c.check
        t = minute / 60
        if minute % 300 == 0:
            u5 = 0.0
        n = plan(u5, 300 - minute % 300, u7, hours - t, c).agents if work(t) else 0
        rows.append((t, u5, u7, n))
        spent = min(n * burn(t) * c.check, 1 - u5, (1 - u7) / c.ratio)
        u5, u7 = u5 + spent, u7 + spent * c.ratio
    rows.append((hours, u5, u7, 0))
    return rows
