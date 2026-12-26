# Prompt template: run a feedback loop

Replace every `<…>`, delete the lines that do not apply, and paste it to an agent. An answer of "unknown" is
allowed: the agent must then find out during the baseline.

```text
Drive a metric to its target with a controlled feedback loop. Do not change anything until the baseline is done.

LOOP CARD
- Metric and setpoint: <metric> = <target>, acceptable band ± <tolerance>
- Guard metric (must not get worse): <metric, limit>
- Sensor: run `<command>`; read <field>
- Actuator: <one knob, file or flag>; range <min>..<max>; smallest step <step>; undo with <command>
- Error: <setpoint − measurement | log(setpoint / measurement)>; raising the knob <raises | lowers> the metric
- Gain: remove about <0.5> of the error per step
- Cadence: an action is fully visible after <time | runs | steps>; never correct sooner, but read the guard
  at every sample and retreat on the first break (a batch of readings must stop itself when the guard breaks)
- Stability check: if the error changes sign without shrinking, halve the gain; if it grows twice in a row,
  roll back to the last good value and recheck the direction
- Stop rule: success = in band <3> independent measurements in a row with the guard intact;
  budget = <10> steps or <time/cost>; stall = no improvement beyond noise for <3> steps; rollback = guard broken

PROCEDURE
1. Baseline: run the sensor <3–5> times unchanged; report the mean and the spread (noise). Widen the band to
   at least twice the noise, or average more runs.
2. Make one small reversible move to confirm that the knob moves the metric in the expected direction.
   Then print the filled-in card.
3. Loop: measure → compute the error → do nothing inside the band, otherwise change only this one knob by
   gain × error in the confirmed direction, within its range → wait one cadence → measure. Compute the step
   from the last two settled readings (change in metric per change in knob) instead of guessing it. If the
   metric jumps while the knob did not move, the system changed: retreat once if the guard broke, wait, and
   recompute from fresh readings.
4. Log every step as: step | knob | metric | error | guard | decision
5. Stop at the first stop rule that fires. Do not edit the sensor, the target or the guard to get there.

REPORT
The final card, the full log, which stop rule fired, the final knob value, and a fresh measurement of it.
```
