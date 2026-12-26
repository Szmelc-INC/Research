# Worked example: a loop whose knob changes strength

A loop removes an error by turning a knob. It believes that one unit of the knob removes one unit of error. That was
true when it was tuned, but every 15 episodes the real effect jumps to somewhere between 1/4 and 4. The simulation is
[`drifting_knob.py`](drifting_knob.py) (Python standard library only).

## The two loops

| | Lower loop | Upper loop (arm D) |
|---|---|---|
| Watches | Error, one step late, with noise | Log of one finished episode (25 steps) |
| Compares with | Zero | Effect ratio 1 (observed ÷ predicted change) |
| Turns | The knob, by 0.3 × error ÷ believed effect | The believed effect, × ratio |
| Holds when | – | The ratio is within a factor of 1.25 of 1, or the moves were too small to tell |
| Fast guard | Halves its step when the error outgrows its start | None, it is too slow for that |

## Result

Output of `python3 -I drifting_knob.py`: 200 paired seeds, 60 episodes each. Arm B was tuned on other seeds, separately
for each table.

The knob changes strength every 15 episodes:

| arm                                        | mean error | vs A (± 2 SE)     | episodes settled | meta-changes |
|--------------------------------------------|------------|-------------------|------------------|--------------|
| A frozen loop                              |      0.160 |   +0.000 ± 0.000  |              86% |          0.0 |
| B best fixed gain in hindsight (0.37)      |      0.160 |   +0.000 ± 0.008  |              89% |          0.0 |
| C every step, blames the latest move       |     11.959 |  +11.799 ± 0.241  |              14% |            - |
| D gated: retune once per episode           |      0.072 |   -0.088 ± 0.008  |              99% |          2.7 |
| E = D + third level on the meta-gain       |      0.075 |   -0.085 ± 0.008  |              98% |          5.1 |
| F = D without the fast guard               |      0.172 |   +0.012 ± 0.028  |              98% |          2.9 |
| G every step, matched to the visible move  |      0.068 |   -0.092 ± 0.008  |             100% |            - |

Nothing drifts:

| arm                                        | mean error | vs A (± 2 SE)     | episodes settled | meta-changes |
|--------------------------------------------|------------|-------------------|------------------|--------------|
| A frozen loop                              |      0.062 |   +0.000 ± 0.000  |             100% |          0.0 |
| B best fixed gain in hindsight (0.37)      |      0.052 |   -0.009 ± 0.000  |             100% |          0.0 |
| C every step, blames the latest move       |     12.997 |  +12.935 ± 0.215  |              13% |            - |
| D gated: retune once per episode           |      0.062 |   +0.000 ± 0.000  |             100% |          0.0 |
| E = D + third level on the meta-gain       |      0.062 |   +0.000 ± 0.000  |             100% |          0.0 |
| F = D without the fast guard               |      0.062 |   +0.000 ± 0.000  |             100% |          0.0 |
| G every step, matched to the visible move  |      0.062 |   -0.000 ± 0.000  |             100% |            - |

(Changes of arms C and G are not counted; they may retune at every step.)

- **D** needs about one correction per jump. No fixed gain can do this (B), because the right one keeps moving.
- **C** retunes at every step and compares each new reading with the latest move, whose effect is not visible yet. It learns
  noise and blames the wrong move, and is far worse than having no upper loop, even when nothing drifts.
- **G** is just as fast but matches the reading to the move that caused it, and to the belief held at that time. It is slightly
  better than D. So the fault of C is the wrong match, not the speed. G has to know the delay, though; D only needs the
  episode to be over before it judges, and fits the logged moves with the same one-step shift.
- **E** has nothing to improve: D already fixes a jump in about one move. The third level is removed.
- **Nothing drifts:** D never acts and gains nothing. A one-time sweep (B) is the better tool there.

## What the first versions got wrong

The first comparison had only C as the fast arm, and the skill concluded "never retune inside an episode". Arm G shows that
this was too strong: C had changed two things at once.

The very first run also had no fast guard, and D (arm F here) was no better than the frozen loop. A loop adapted to a weak knob is
tuned hard; when the knob then turns strong, one episode blows up before the upper loop gets to see it. The cure was not a
faster upper loop but a brake in the lower one. All arms in the table have it, except F.

`python3 -I drifting_knob.py --check` verifies these claims; `--trace` prints one meta-log.
