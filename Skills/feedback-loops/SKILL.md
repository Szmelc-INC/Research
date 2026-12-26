---
name: feedback-loops
description: Method for driving a number to a target by repeated measure → compare → adjust without oscillating, stalling or looping forever. Load it BEFORE the first measurement or change whenever a task says to get, keep or hold a metric at / below / above a value by adjusting something (latency, error rate, cost, coverage, flaky tests, queue depth, workers, rate limit, learning rate, loss), when a tuning loop or training run oscillates, diverges or plateaus, when writing an autoscaler, retry, rate-limit or other controller, or for "keep going until X". Not for one-shot fixes with a known answer.
---

# Self-regulating feedback loops

You are the controller. Write the loop down, prove that the sensor works, then take measured,
computed steps until a stop rule fires. Most failed loops fail for one of three reasons: nobody measured the noise,
the next action came before the last one showed its effect, or there was no rule for giving up.

**Skip this skill** when the fix is known (just do it), when nothing can be measured (build the sensor
first), or when a wrong action cannot be undone (ask a human; do not iterate on it).

**Cheap sensor, one knob, nothing drifts?** Sweep a coarse grid in parallel first, then use the loop only to
refine around the best value. The rest of the skill (noise, guard, stop rules, report) still applies.

## 1. Fill in the loop card before the first change

Fill it in from the task and the baseline (section 2, step 1); only then touch the knob. **Required output:** the
final report contains this table, all eight rows, with the measured values. A loop without a visible card
cannot be reviewed.

| Field | Question it answers |
|---|---|
| **Setpoint / metric** | Which number, which target, which tolerance band? Add one **guard metric** that must not get worse. |
| **Sensor** | Which exact command prints the number? How noisy is it (spread of 3–5 runs with no change)? |
| **Actuator** | Which one knob do you turn? Its minimum, maximum, smallest step, and how to undo it. |
| **Error** | Setpoint − measurement, signed; log(setpoint / measurement) when the knob acts multiplicatively. |
| **Gain** | What fraction of the error should one action remove? |
| **Cadence** | How long until an action is fully visible in the sensor? Decide no more often than that. |
| **Stability check** | What pattern in the history means "too aggressive", and what do you do then? |
| **Stop rule** | Success, budget, stall and rollback conditions, as numbers. |

If the target must hold "always" or "for any seed", the metric is the worst case or the pass rate over many
runs, not one reading. If a field stays empty, that is the next thing to work on. A ready-to-paste version
for another agent is in [`prompt.md`](prompt.md).

## 2. Run the loop

1. **Baseline.** Run the sensor 3–5 times without changing anything. The spread is the noise. Set the
   band to at least twice the noise; if the target needs a tighter band, average more runs first.
2. **Check the sign.** Make one small, reversible move. Confirm that the metric moves, and in the
   expected direction. If raising the knob *lowers* the metric, a positive error means turning the knob down.
   If the metric does not move, the knob or the sensor is wrong: fix that, do not push harder.
3. **Iterate.** Measure → error → if inside the band, do nothing → otherwise change *one* knob by
   gain × error, clamped to its limits → wait one cadence → measure again. Log every pass:

   `step | knob | metric | error | guard | decision`

4. **Check stability** from the log after every step (section 3).
5. **Stop** when a stop rule fires (section 4). Confirm the final value with fresh measurements that you did
   not use for tuning. Report the final card, the log and which rule fired. If the target is out of reach for
   this knob, say so with the best value found; never move the target or the sensor to claim success.

## 3. Gain, cadence and stability

Let **D** be the number of further decisions you make before the effect of one becomes visible.

- **Best: make D = 0.** Wait for the effect, then decide. A gain of 0.5–1 is then safe if your estimate of
  the knob's effect is roughly right; the loop turns unstable at 2.
- **Cadence limits corrections, not looking.** Read the metric and the guard at every sample, also while you wait
  for an effect, and retreat on the first guard break. If you take several readings in one command, make that
  command stop itself as soon as the guard breaks.
- **Compute the step, do not guess it.** Two settled readings at different knob values give the knob's effect:
  `next = knob + gain × (target − metric) × (knob₂ − knob₁) / (metric₂ − metric₁)`. Creeping up in fixed
  small steps wastes the budget; a computed step usually lands near the target in 2–3 moves. First
  transform the metric so that it is roughly linear in the knob: log for multiplicative effects, `1 / latency` for a
  queue near saturation (latency explodes there, so a straight line through raw latency overshoots). Never
  extrapolate further than about twice the range you have measured.
- **After a disturbance the old slope is wrong.** If the metric jumps while the knob did not move, the system
  changed. When the guard breaks, retreat once, at once (×0.5), and then wait for the effect instead of
  cutting again. Then recompute the step from fresh readings; do not creep back up from the bottom.
- **Remember the edges.** The knob value at which the guard last broke is a hard ceiling until fresh readings
  prove otherwise: stay at least 10 % below it, whatever the computed step says.
- **If you must act while blind (D ≥ 1)**, start at a gain of about `1 / (3(D+1))`. The loop turns unstable
  near `π / (2D+1)`. More delay always means less gain, so speed up the sensor before you push harder.
- **Unknown effect size?** Probe gently and retreat sharply: ×1.1–1.5 while it improves, ×0.5 and undo the
  step when it gets worse. Use a bisection as soon as you have one value on each side of the target.

These limits hold for a knob whose changes accumulate and one fixed delay. Treat them as starting points and
let the log decide:

| Pattern in the log | Meaning | Do |
|---|---|---|
| Error changes sign, amplitude not shrinking | Gain too high for the delay | Halve the gain or wait longer; never "correct harder" |
| \|Error\| grows two steps in a row, beyond noise | Diverging, or the sign is wrong | Roll back to the last good value, recheck the sign, halve the gain |
| Error is constant outside the band | Correction rounds to nothing, or a steady load holds it there | Force the smallest step, or add a slowly accumulating (integral) term |
| Knob sits at its limit | Actuator saturated | Stop accumulating error; this knob cannot do it, pick another or report |
| Metric good, guard worse | The loop is gaming its sensor | Undo; fix the metric |
| Metric wanders inside the band | Noise | Do nothing |
| Each action makes the next one more needed (retries → load → retries) | Positive feedback | Cut that path first: cap, back off, shed |

## 4. Stop rules (set all four before you start)

- **Success:** in the band for N consecutive *independent* measurements (default 3), guard intact.
- **Budget:** maximum steps, time or money (default 10 steps).
- **Stall:** best error not improved by more than the noise for K steps (default 3). Change the knob or the
  model of the problem, or report. Do not repeat the same action.
- **Rollback:** guard broken or diverging. Restore the last good value and verify it by measuring.

A continuous controller (autoscaler, cron job) has no success exit. Give it an alarm instead: knob at its
limit, stale sensor, or more than M reversals per window; on alarm it holds the last good value.

## 5. The card in three domains

| | Code | Ops | ML training |
|---|---|---|---|
| Setpoint / metric | p95 of a benchmark ≤ 50 ms | Utilisation 70 % ± 7 % | Validation loss ≤ target, or best within budget |
| Guard | All tests pass | Error rate, cost | Train/validation gap, gradient norm |
| Sensor | Benchmark, median of 5 runs | Metrics query over a fixed window | Evaluation on a fixed held-out set |
| Typical noise | Machine load, caches | Bursts, sampling | Mini-batches, seeds |
| Actuator | One change per commit | Worker count, rate limit | Learning rate first, then one other setting |
| Undo | `git revert` | Previous value | Last good checkpoint |
| Error | Target − measured, ms | log(target / utilisation); more workers lower it | Target − loss; slope of the smoothed loss |
| Gain | Biggest profiled hotspot first | See section 3 | ×1.1–1.5 up, ×0.5 down |
| Cadence | One full benchmark run | Start-up + metric delay | Enough steps to see a trend above the noise; smoothing adds delay |
| Unstable looks like | A fix and its revert alternate | Replica flapping | Loss oscillates, grows or becomes NaN |
| Stop | Target met 3 times, or 10 commits | Runs forever, with an alarm | Target, patience or compute budget |

In ML, plain gradient descent is itself such a loop: the learning rate is the gain, and it diverges above
2 / (largest curvature). Reduce the learning rate before you change the architecture. Never use the test
set as the sensor.

## Worked example

[`examples/autoscaler.md`](examples/autoscaler.md): one autoscaler, three tunings. The naive one swings
between 1 and 200 workers forever; waiting for the effect settles it in a single move.
