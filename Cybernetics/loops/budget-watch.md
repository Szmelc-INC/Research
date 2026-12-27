# Budget watch

Tells a person when the weekly allowance crosses a threshold or is about to run out early.

**Order:** 2 (watches the budget regulators)
**Source:** `claude-budget-watch.timer` and `.service` (user units), `docs/claude-budget.md` section "Alerts" in `Szmelc-INC/Agentic-101` @ `5b41971`.

| Field | Value |
|---|---|
| **Setpoint / metric** | u₇ on course to reach the reset without running out |
| **Sensor** | `claude-budget watch --source free`: the free usage endpoint, else snapshots |
| **Actuator** | A Discord message; the person is the actuator |
| **Error** | Threshold crossed (50, 75, 90 %) or projected run-out before the reset |
| **Gain** | Severity: warn at 50 and 75 %, fail with a ping at 90 % and for a projected run-out |
| **Cadence** | 15 minutes |
| **Stability check** | Each alert fires once per weekly window; several crossed thresholds send only the highest |
| **Stop rule** | None; a failed send is retried on the next run |

## Failure modes

- **Nobody reacts.** Without a person at the screen it only informs. The planner and the guard must hold on their own.
- **Two watchers.** An older `szmelc-budget-watch.timer` runs at the same minutes, so the same event can be
  reported twice.
