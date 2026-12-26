# Worked example: an autoscaler that flaps

A service runs 15 workers of 10 req/s each. At tick 22 the load jumps from 100 to 300 req/s. An autoscaler
should hold utilisation at 70 %, but its metric arrives 4 ticks late. The simulation is
[`autoscaler.py`](autoscaler.py) (Python standard library only).

## Loop card

| Field | Value |
|---|---|
| Setpoint / metric | Utilisation 0.70 ± 0.07; guard: number of scaling moves |
| Sensor | Utilisation query, 2 % noise, 4 ticks late |
| Actuator | Worker count, 1..200, whole workers |
| Error | log(0.70 / utilisation), because workers act multiplicatively; more workers lower utilisation, so the correction has the opposite sign |
| Gain | Varied below |
| Cadence | Varied below; an action is visible after 5 ticks |
| Stability check | Repeated swings from one limit to the other = gain too high for the delay |
| Stop rule | Continuous loop; for the comparison, "settled" = in band from that tick to the end of the run |

## Result

Output of `python3 -I autoscaler.py`; "settled after" counts from the load jump:

| variant                                     | settled after | in band | workers min..max | moves |
|---------------------------------------------|---------------|---------|------------------|-------|
| A naive: act every tick, gain 1             |         never |      5% |       1..200     |    96 |
| B low gain: every tick, gain 1/(3(D+1))     |      28 ticks |     80% |      15..42      |    27 |
| C wait for effect: every D+1 ticks, gain 1  |       9 ticks |     93% |      15..43      |     1 |

- **A** corrects the whole error on every tick, although four earlier corrections are still invisible. Its
  gain of 1 is above the stability limit for D = 4 (about 0.35), so even 2 % noise grows into full swings
  between the limits. It was flapping before the load ever changed.
- **B** keeps the fast cadence and lowers the gain to 1/15. It is stable but slow.
- **C** keeps the gain and waits until the last action is visible (D = 0). One move is enough. The nine ticks
  are 4 of sensor delay plus the wait for the next decision.

## What the first version got wrong

With some noise seeds B stopped at 38 workers, just outside the band, and never moved again: its correction
of 0.3 workers was rounded to zero. That is the "error is constant outside the band" row in the skill's
stability table. The fix is a minimum step of one worker whenever the error is outside the band.

`python3 -I autoscaler.py --check` repeats the comparison for 50 seeds and verifies the stability limits
quoted in the skill for D = 0..8.
