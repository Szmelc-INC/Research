# Budget planner

Decides how many agents run, and at what effort, so that the weekly Claude allowance is used up near its reset and the 5-hour window never runs dry in the middle of a task.

**Order:** 2 (sizes the worker pool)
**Source:** `internal/budget/plan/plan.go` in `Szmelc-INC/Agentic-101` @ `5b41971`; ported to [`budget.plan`](../algorithms/cybernetics/budget.py) and tested against the Go golden cases.

| Field | Value |
|---|---|
| **Setpoint / metric** | u₇ ≈ 1 at the weekly reset; guard metric: u₅ < 0.89 |
| **Sensor** | Usage endpoint, else a probe request, else local snapshots; cached, so some minutes old |
| **Actuator** | Number of agents N (0–8, whole numbers) and an effort shift (−1, 0, +1) |
| **Error** | Pressure P = (1 − u₇) / (0.2 · T₇ / 5): allowance left over what full throttle could still burn |
| **Gain** | N₇ = ⌈8 · P / 0.5⌉, capped by N₅ = ⌊(0.89 − u₅) / (0.0043 · min(15, t₅))⌋ |
| **Cadence** | Each autopilot tick (1 min); the cap looks ahead 15 min, or to the 5h reset if that is sooner |
| **Stability check** | N₅ predicts the burn, so u₅ stays below 0.89 while the true burn is at most 0.0043 per agent and minute |
| **Stop rule** | No new agents at u₅ ≥ 0.80 or u₇ ≥ 0.90; PAUSE at u₅ ≥ 0.89; at most 1 agent on non-live data |

The autopilot runs the same function with other constants (spawn stop 0.88, pause 0.97, burn 0.0054).

## Failure modes

- **It cannot pace the week by counting agents.** With the default constants one agent working without a break burns
  0.0043 · 60 = 26 % of a 5h window per hour, so the weekly allowance lasts about 19 hours of such work. Pacing over
  seven days would need about 0.1 agents, and the actuator only offers 0 or 1. In the closed-loop simulation
  ([`budget.simulate`](../algorithms/cybernetics/budget.py), steady work) 90 % of the week is gone after 26 hours, and
  the 5h cap is what limits the pool, not the pace law. The knob that could pace is *when* agents run (duty),
  which the formula treats as a constant.
- **The burn constant drifts.** If agents really burn three times the estimate, the cap fails and u₅ hits 1 (simulated).
  Recalibrating the constant from measured burn is a slower loop, and today a person runs it.
- **Stale sensor.** On snapshots the planner allows one agent only: it degrades instead of trusting old data.
