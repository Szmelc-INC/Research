# Pace regulator

Moves the autopilot's worker cap up or down so that the 5-hour window lands near its target at the reset and the weekly allowance is neither wasted nor gone early.

**Order:** 2 (sets the worker cap that the scheduler obeys)
**Source:** `internal/autopilot/regulate.go` and `pace.go`, limits in `config.go`, `Szmelc-INC/Agentic` @ `71cf570`; not ported to this repository.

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
the planner's pace law cannot reach, and it corrects the pace from the measured burn rate instead of a constant. Whether that is
enough to spread a week of steady work has not been simulated here.

## Failure modes

- **Coarse ladder, short memory.** The levels are whole workers and every new 5h window starts again at level 1, so whatever the regulator
  learned about the pace in the last window is lost.
- **The rate is measured over one interval.** A worker that starts or ends inside the 30 minutes changes the reading, and the
  projection extends it to the reset. The dead band and the reversal limit dampen this; nothing averages it.
- **A lower level acts late.** Running workers are never stopped, so a step down only shows when one of them finishes. The
  [guard](autopilot-guard.md) stays the safety layer.
- **Starved queue.** With fewer workers running than allowed, a higher cap does nothing. The regulator detects this and keeps its level.
