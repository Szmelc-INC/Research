"""The pace regulator of the autopilot: a worker cap that follows the measured burn of the 5h window.

``regulate_step`` and ``speedrun_hours`` port the decision rules of Szmelc-INC/Agentic at 71cf570
(internal/autopilot/regulate.go, pace.go and internal/budget/plan/burn.go); see loops/pace-regulator.md.
``PaceRegulator`` holds the state between the steps and plugs into ``budget.simulate``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

LADDER = ((0, "NORMAL"), (1, "NORMAL"), (1, "HIGH"), (2, "HIGH"), (3, "HIGH"), (4, "HIGH"))  # workers, mode
SPEED_ON, SPEED_OFF = 0.90, 0.75       # share of the windows left that the unspent allowance must fill


@dataclass(frozen=True)
class RegLimits:
    """Regulator limits (defaults of config.go)."""

    spawn5: float = 0.88
    hold5: float = 0.97
    hold7: float = 0.985
    land5: float = 0.95
    band5: float = 0.05
    max_workers: int = 0               # cuts the ladder off (0 = whole ladder)
    max_reversals: int = 2             # more than this many freeze the level (a constant in the Go code)
    start_level: int = 1               # level at the start of every 5h window (1 in the Go code)
    fixed_target: bool = False         # experiment, not in the Go code: one budget per window, set at its start

    @property
    def top(self) -> int:
        if self.max_workers <= 0:
            return len(LADDER) - 1
        return max(i for i, (n, _) in enumerate(LADDER) if n <= self.max_workers)


@dataclass(frozen=True)
class Sample:
    """One budget reading: time in seconds, used shares, hours to the 7d reset, minutes to the 5h reset."""

    at: int
    u5: float
    u7: float
    h7: float
    m5: int

    @property
    def window(self) -> int:
        """The 5h reset time in 10 min buckets."""
        return (self.at + self.m5 * 60 + 300) // 600 * 600


@dataclass(frozen=True)
class RegState:
    level: int = 0
    window: int = 0
    last: Sample | None = None
    last_dir: int = 0
    reversals: int = 0


def regulate_step(st: RegState, s: Sample, running: int, ratio: float, lim: RegLimits | None = None,
                  speedrun: float = 0.0) -> tuple[RegState, str]:
    """One decision: state and new sample give the new state and the reason. ``speedrun`` > 0: hours to the deadline."""
    lim = lim or RegLimits()
    top = lim.top
    st = replace(st, level=max(0, min(st.level, top)))
    if st.last is None or abs(s.window - st.window) > 1800:
        level, why = min(lim.start_level, top), "first sample" if st.last is None else "new 5h window"
        if speedrun > 0:
            level, why = top, "speedrun → top level"
        return RegState(level, s.window, s), why
    if s.u5 + 0.02 < st.last.u5:
        return replace(st, last=s), "usage dropped inside the same 5h window"
    dt = (s.at - st.last.at) / 3600
    if dt < 0.2:
        return st, "too soon"
    t5, t7 = s.m5 / 60, max(s.h7, 0.1)
    if speedrun > 0:
        t5, t7 = min(t5, speedrun), min(t7, speedrun)
    proj = s.u5 + max(0.0, s.u5 - st.last.u5) / dt * t5
    target = s.u5 + (1 - s.u7) / ratio / t7 * min(t5, t7)
    if lim.fixed_target and speedrun <= 0:     # the even share of what was left when the window started
        h7 = t7 + 5 - t5
        target = ((1 - s.u7) / ratio + s.u5) / h7 * min(5.0, h7)
    gap = min(lim.land5, target) - proj
    step = 0
    if s.u5 >= lim.spawn5:
        why = "past the spawn stop"
    elif st.reversals > lim.max_reversals:
        why = "frozen"
    elif gap > lim.band5 and st.level == top:
        why = "under target, ladder at its top"
    elif gap > lim.band5 and running < LADDER[st.level][0]:
        why = "under target, but fewer workers run than allowed"
    elif gap > lim.band5:
        step, why = top - st.level if speedrun > 0 else 1, "under target"
    elif gap < -lim.band5:
        step, why = -1, "over target"
        if proj >= lim.hold5 and t5 > 1:
            step, why = -2, "would hit the hold limit before the reset"
    else:
        why = "in band"
    if step:
        sign = 1 if step > 0 else -1
        st = replace(st, reversals=st.reversals + (st.last_dir not in (0, sign)), last_dir=sign,
                     level=max(0, min(st.level + step, top)))
    return replace(st, last=s), why


def speedrun_hours(u5: float, u7: float, h7: float, m5: float, ratio: float, was: bool, lim: RegLimits) -> float:
    """Hours to the weekly reset when the unspent allowance fills (nearly) every 5h window left, else 0."""
    if h7 <= 0:
        return 0.0
    need = max(0.0, lim.hold7 - u7) / ratio
    have = max(0.0, lim.land5 - u5) + lim.land5 * max(0.0, h7 - m5 / 60) / 5
    return max(h7, 0.1) if need > 0 and need >= (SPEED_OFF if was else SPEED_ON) * have else 0.0


@dataclass
class PaceRegulator:
    """The regulator with its memory. ``cap`` runs a step when one is due and returns the worker cap.

    ``ratio`` is the weekly share of one 5h window as the regulator knows it. ``phase`` shifts its clock against the
    window start, in minutes. ``trace`` keeps (hour, level, reversals, reason) of every step.
    """

    ratio: float = 0.20
    lim: RegLimits = field(default_factory=RegLimits)
    every: float = 30.0
    phase: float = 0.0
    auto_pace: bool = True             # speedrun near the weekly reset

    def __post_init__(self) -> None:
        self.state, self.speedrun = RegState(), 0.0
        self.trace: list[tuple[float, int, int, str]] = []

    def cap(self, minute: float, u5: float, m5: float, u7: float, h7: float, running: int) -> int:
        if not self.trace or math.isclose((minute - self.phase) % self.every, 0):
            lim = self.lim
            if self.auto_pace:
                self.speedrun = speedrun_hours(u5, u7, h7, m5, self.ratio, self.speedrun > 0, lim)
                lim = replace(lim, max_workers=0) if self.speedrun else lim
            self.state, why = regulate_step(self.state, Sample(round(minute * 60), u5, u7, h7, int(m5)), running,
                                            self.ratio, lim, self.speedrun)
            self.trace.append((minute / 60, self.state.level, self.state.reversals, why))
        return LADDER[self.state.level][0]
