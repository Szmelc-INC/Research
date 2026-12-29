"""The budget governor of the autopilot: planner, guard, and a closed-loop simulation.

``plan`` and ``guard`` port the decision rules of Szmelc-INC/Agentic at 71cf570
(internal/budget/plan/plan.go and internal/autopilot/engine.go); see loops/budget-planner.md.
``BurnForecast`` is an experiment on top (simulation only): it learns the burn that the planner takes as a constant.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from .forecast import negative_binomial_quantiles
from .regulator import PaceRegulator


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


def plan(u5: float, min_to_5h: float, u7: float, h_to_7d: float, c: Consts | None = None, live: bool = True,
         n5: int | None = None) -> Plan:
    """How many agents to run now. u5 and u7 are the used shares (0..1) of the two windows.

    ``n5`` replaces the cap that is computed from the constant burn estimate.
    """
    c = c or Consts()
    t7, t5 = max(h_to_7d, 0.1), max(min_to_5h, 0.0)
    pressure = (1 - u7) / (c.ratio * t7 / 5)
    intensity = pressure / c.duty
    n7 = max(1, min(c.nmax, math.ceil(intensity * c.nmax)))
    if n5 is None:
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


@dataclass
class BurnForecast:
    """A predictive cap that learns: gamma belief about the burn per agent-minute, corrected after every check.

    ``agents`` returns the largest pool whose burn until the next check stays under the pause line with probability
    ``quantile`` (None = on average). Burn counts in packets of ``unit``; ``keep`` forgets old evidence, and ``prior``
    is what the planner's constant is worth, in agent-minutes. With ``gain`` > 0 a second loop checks the promise: every
    burn above its forecast widens the forecast, every burn below narrows it a little, until misses are as rare as
    1 - ``quantile``. That covers what the Poisson belief does not know, such as bursts shared by all agents.
    """

    c: Consts = field(default_factory=Consts)
    quantile: float | None = 0.95
    keep: float = 0.8
    prior: float = 60.0
    unit: float = 0.01
    gain: float = 0.0

    def __post_init__(self) -> None:
        self.a, self.b = self.c.b5 / self.unit * self.prior, self.prior
        self.margin = 0.0                  # log of the factor on the forecast

    def observe(self, agent_minutes: float, spent: float) -> None:
        if agent_minutes > 0:              # an idle pool says nothing about the burn
            if self.gain and self.quantile is not None:
                miss = spent > self.burn(agent_minutes)
                self.margin = max(0.0, self.margin + self.gain * (miss - (1 - self.quantile)))
            self.a = self.keep * self.a + spent / self.unit
            self.b = self.keep * self.b + agent_minutes

    def burn(self, agent_minutes: float) -> float:
        if self.quantile is None:
            return self.unit * self.a / self.b * agent_minutes
        return math.exp(self.margin) * self.unit * float(
            negative_binomial_quantiles(self.a, self.b, agent_minutes, np.array(self.quantile)))

    def agents(self, u5: float, minutes: float) -> int:
        probe = int(u5 < 0.01)             # a fresh window always runs one agent: a pool that stays idle never learns
        return next((n for n in range(self.c.nmax, 0, -1) if u5 + self.burn(n * minutes) <= self.c.pause5), probe)


def simulate(burn: Callable[[float], float], hours: float = 168.0, u7: float = 0.0, c: Consts | None = None,
             work: Callable[[float], bool] = lambda t: True,
             cap: BurnForecast | None = None,
             regulator: PaceRegulator | None = None) -> list[tuple[float, float, float, int]]:
    """Closed loop: every ``check`` minutes the planner resizes the pool, which then burns allowance.

    ``burn(t)`` is the true 5h burn per agent and minute at hour t; the planner only knows ``c.b5``.
    ``work(t)`` says whether anybody runs agents at hour t. ``cap`` replaces the
    constant-burn cap by a learning one. ``regulator`` limits the pool on top, as in the autopilot; a lower cap stops
    workers at once, while the real one waits until they finish. Rows: (hour, u5, u7, agents).
    """
    c = c or Consts()
    rows, u5, n, steps = [], 0.0, 0, round(hours * 60 / c.check)
    for k in range(steps):
        minute = k * c.check
        t = minute / 60
        if minute % 300 == 0:
            u5 = 0.0
        n5 = cap.agents(u5, c.check) if cap else None
        limit = regulator.cap(minute, u5, 300 - minute % 300, u7, hours - t, n) if regulator else c.nmax
        n = min(limit, plan(u5, 300 - minute % 300, u7, hours - t, c, n5=n5).agents) if work(t) else 0
        rows.append((t, u5, u7, n))
        spent = min(n * burn(t) * c.check, 1 - u5, (1 - u7) / c.ratio)
        if cap:
            cap.observe(n * c.check, spent)
        u5, u7 = u5 + spent, u7 + spent * c.ratio
    rows.append((hours, u5, u7, 0))
    return rows
