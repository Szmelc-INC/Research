# Pace regulator

Moves the autopilot's worker cap up or down so that the 5-hour window lands near its target at the reset and the weekly allowance is neither wasted nor gone early.

**Order:** 2 (sets the worker cap that the scheduler obeys)
**Source:** `internal/autopilot/regulate.go` and `pace.go`, limits in `config.go`, `Szmelc-INC/Agentic` @ `71cf570`; ported to [`regulator`](../algorithms/cybernetics/regulator.py) and tested against the Go test cases.

| Field | Value |
|---|---|
| **Setpoint / metric** | Projected u₅ at the 5h reset = min(0.95, u₅ + need₇ · min(t₅, t₇)), with need₇ = (1 − u₇) / (ratio · t₇) in 5h shares per hour |
| **Sensor** | The planner's reading; the burn rate is the change of u₅ since the last sample |
| **Actuator** | A ladder of six levels, workers × mode: 0, 1, 1 (HIGH), 2, 3, 4; `reg_max_workers` can cut its top off |
| **Error** | Target minus projection, where projection = u₅ + rate · t₅ |
| **Gain** | One level per step; two levels down when the projection reaches the hold limit (0.97) with over an hour left |
| **Cadence** | 30 minutes; a step less than 12 minutes after the last sample is skipped |
| **Stability check** | Dead band of ±0.05; more than two reversals of direction in one 5h window freeze the level until the next window |
| **Stop rule** | None. It holds the level on data that is not live, past the spawn stop (u₅ ≥ 0.88) and while the kill switch is on; a new window starts at level 1 |

The numbers are the defaults in `config.go`. A slower layer (`pace.go`) feeds it before every step: the ratio comes from measured limits
when they are known (while a manual ratio is in force, the lower of the two), and when the unspent weekly allowance fills at least 90 % of what the remaining windows can carry, a *speedrun* opens the whole ladder and
starts at its top. It ends below 75 %, so readings near the line do not toggle it.

## What it changes for the planner

It addresses two failure modes of the [budget planner](budget-planner.md). Its ladder has a level with zero workers, which
the planner's pace law cannot reach, and it corrects the pace from the measured burn rate instead of a constant.

**That helps, but it does not pace the week.** In the closed-loop simulation
([`budget.simulate`](../algorithms/cybernetics/budget.py) with a `PaceRegulator`, work always waiting) the regulator moves the point where
90 % of the weekly allowance is gone from 26 to 75 hours; with the autopilot's own constants from 23 to 70. An even pace would get there
after 151 hours. Hours until 90 % of the week is gone:

<!-- table:pace -->
| Setting | No regulator | As built | Never freezes | Starts at level 0 | Fixed target per window |
| --- | --- | --- | --- | --- | --- |
| Planner defaults | 26 h | 75 h | 85 h | 116 h | 150 h |
| … true burn × 0.5 | 30 h | 125 h | 125 h | 164 h | 149 h |
| … true burn × 2 | 21 h | 40 h | 45 h | 115 h | 85 h |
| … ratio 0.1 | 52 h | 65 h | 90 h | 161 h | 150 h |
| Autopilot constants | 23 h | 70 h | 85 h | 116 h | 150 h |
<!-- /table -->

The last three columns change one thing each:

- **Never freezes** removes the reversal limit. It gains between 0 and 25 hours.
- **Starts at level 0** opens every 5h window without a worker instead of with one. It costs the built version a lot: the first half hour
  alone is, at the defaults, most of a window's even share, and more than all of it at twice the burn, where this change helps most. It is no clean fix
  alone: at half the burn the level freezes in nearly every window and the week ends later than an even pace would.
- **Fixed target per window** is an experiment that the Go code does not have. The built target is u₅ + need₇ · t₅: it starts from what is
  already spent, so it moves up with every overspend. After a pause the measured rate is 0, the projection falls below that target, and the
  worker is let in again, even when the window has used several times its share. A target set once per window, the even share of
  what was left at its start, remembers the overspend. That alone brings the default case close to the even pace.

At twice the burn the fixed target is not enough either, because of that first half hour at level 1.

The simulation favours the regulator in one point: a lower level stops workers at once, while real ones run on until they finish. It
also leaves out the guard, the trickle worker and an empty queue, and it lets HIGH mode burn as much as NORMAL. The
timing of the steps matters a little: a clock that starts 15 minutes later gives 75 instead of 70 hours.

## Failure modes

- **The target forgets.** It is measured from the current u₅, so an overspend inside a window is never paid back in that window (see above).
- **The freeze can lock the worker in.** One worker burns too much and none too little, so the level alternates between 0 and 1. The third
  reversal freezes it, in the simulated first windows at level 1, and the window then runs to the spawn stop.
- **Coarse ladder, short memory.** The levels are whole workers and every new 5h window starts again at level 1, so whatever the regulator
  learned about the pace in the last window is lost.
- **The rate is measured over one interval.** A worker that starts or ends inside the 30 minutes changes the reading, and the
  projection extends it to the reset. The dead band and the reversal limit dampen this; nothing averages it.
- **A lower level acts late.** Running workers are never stopped, so a step down only shows when one of them finishes. The
  [guard](autopilot-guard.md) stays the safety layer.
- **Starved queue.** With fewer workers running than allowed, a higher cap does nothing. The regulator detects this and keeps its level.
