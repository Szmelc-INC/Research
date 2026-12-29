# Autopilot guard

Stops unattended workers before the usage limit does, and lets them save their work first.

**Order:** 1
**Source:** `guard` in `internal/autopilot/engine.go`, limits in `config.go`, hold hook in `hook.go`, `Szmelc-INC/Agentic` @ `71cf570`; the regular phase is ported to [`budget.guard`](../algorithms/cybernetics/budget.py).

| Field | Value |
|---|---|
| **Setpoint / metric** | u₅ < 0.97 and u₇ < 0.985; essential variable: no worker dies in the middle of a step |
| **Sensor** | The planner's reading, refreshed on every tick |
| **Actuator** | Three positions: run, hold (workers may only call `git`, `sz`, …), kill (stop the units) |
| **Error** | Distance to the thresholds; only the sign matters |
| **Gain** | Bang-bang: hold at 0.97 / 0.985, kill at 0.99 / 0.993 |
| **Cadence** | 1 minute (a user timer) |
| **Stability check** | Hysteresis: in the regular phase a hold is lifted only when u₅ < 0.5, which only a window reset causes |
| **Stop rule** | None, it runs until the timer goes off; two workers that fail within 5 minutes stop the whole autopilot |

Spawning ends earlier, at u₅ ≥ 0.88 (drain). Then a single *trickle* worker may use the rest, with its own hold and
kill limits (0.995 / 0.999); a hold is lifted for it once the regular workers are gone. After a run that found nothing to
do it pauses for 15 minutes, doubling with each further one.

## Failure modes

- **Hold needs cooperation.** The hold works through a Claude Code hook. Without the hook only the kill limit is left.
- **Two sets of thresholds.** The planner's defaults stop at 0.80 / 0.89, the autopilot at 0.88 / 0.97. Both are
  right in their own place; mixing them up gives wrong conclusions about "the" limit.
- **No reading, no guard.** If the plan command fails, the tick ends before the guard runs. The next tick retries, but
  during a long outage nothing enforces the hold.
