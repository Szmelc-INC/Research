# Budget planner

Decides how many agents run, and at what effort, so that the weekly Claude allowance is used up near its reset and the 5-hour window never runs dry in the middle of a task.

**Order:** 2 (sizes the worker pool)
**Source:** `internal/budget/plan/plan.go` in `Szmelc-INC/Agentic` @ `71cf570`; ported to [`budget.plan`](../algorithms/cybernetics/budget.py) and tested against the Go golden cases.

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

The autopilot runs the same function with other constants: spawn stop 0.88, pause 0.97, burn 0.0054 (defaults in
`internal/autopilot/config.go`). The ratio of 0.2 is only the fallback: when a ratio measured from the limits is at most a day old, the
planner uses that one, and a value set by hand beats both. On top the [pace regulator](pace-regulator.md) caps the pool, so the
autopilot runs at most the smaller of the two numbers.

## Failure modes

- **It cannot pace the week by counting agents.** With the default constants one agent working without a break burns
  0.0043 · 60 = 26 % of a 5h window per hour, so the weekly allowance lasts about 19 hours of such work. Pacing over
  seven days would need about 0.1 agents, but the pace law never goes below 1. In the closed-loop simulation
  ([`budget.simulate`](../algorithms/cybernetics/budget.py), steady work) it runs 1–3 agents until the 5h cutoffs stop them, and
  90 % of the week is gone after 26 hours; with the ratio at 0.1 it is 52 hours. The knob that could pace is *when*
  agents run (duty), which the formula treats as a constant. Real workers also wait and finish, so this is an upper bound
  on the speed, not a forecast. The [pace regulator](pace-regulator.md) can stop all workers and stretches the 26 hours to 75,
  which is still far from seven days.
- **The burn constant drifts.** If agents really burn three times the estimate, the cap fails and u₅ hits 1 (simulated).
  Recalibrating the constant from measured burn is a slower loop, and today a person runs it. In simulation a learned
  forecast in its place cuts the overshoot ([note](../notes/forecasting.md)). The planner already computes that
  learned cap in shadow mode: it is logged next to the constant one and changes nothing yet.
- **Stale sensor.** On snapshots the planner allows one agent only: it degrades instead of trusting old data.
