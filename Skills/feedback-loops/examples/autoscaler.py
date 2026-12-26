#!/usr/bin/env python3
"""Worked example: one autoscaling loop, three tunings, one delayed sensor.

Plant: workers serve a load that jumps from 100 to 300 req/s at tick 22.
Sensor: utilisation, 2 % noise, DELAY ticks late (metric scrape + worker start-up).
Law:   workers *= (measured_util / setpoint) ** gain, whole workers, clamped to 1..200.

  python3 -I autoscaler.py          print the comparison table
  python3 -I autoscaler.py --trace  also print each run tick by tick
  python3 -I autoscaler.py --check  verify the claims made in autoscaler.md and SKILL.md
"""
import math
import random
import sys

SETPOINT, BAND = 0.70, 0.07      # target utilisation; dead-band = 10 % of it
DELAY, TICKS, STEP_AT = 4, 160, 22
CAPACITY, LO, HI = 10.0, 1, 200  # req/s per worker; actuator limits
IN_BAND_N = 10                   # settled = in band from here to the end, at least this many ticks


def run(gain, every, dead_band, seed=1):
    rng = random.Random(seed)
    workers, utils, moves = [15], [], 0
    for t in range(TICKS):
        load = 100.0 if t < STEP_AT else 300.0
        utils.append(load / (workers[-1] * CAPACITY))                      # what is true now
        seen = utils[max(0, t - DELAY)] * (1 + rng.gauss(0, 0.02))         # what the loop is told
        n = workers[-1]
        if t % every == 0 and not (dead_band and abs(seen - SETPOINT) <= BAND):
            want = round(n * (seen / SETPOINT) ** gain)
            if want == n and dead_band:  # a small gain must not be rounded away to "no action"
                want += 1 if seen > SETPOINT else -1
            n = min(HI, max(LO, want))
        moves += n != workers[-1]
        workers.append(n)
    after = utils[STEP_AT:]
    ok = [abs(u - SETPOINT) <= BAND for u in after]
    settled = next((i for i in range(len(ok) - IN_BAND_N + 1) if all(ok[i:])), None)
    return {"settled": settled, "in_band": sum(ok) / len(ok), "peak": max(workers),
            "low": min(workers[STEP_AT:]), "moves": moves,
            "utils": utils, "workers": workers}


def grows(gain, delay, ticks=4000):
    """Does a unit error grow in e[t+1] = e[t] - gain * e[t-delay]?"""
    e = [1.0] * (delay + 1)
    for _ in range(ticks):
        e.append(e[-1] - gain * e[-1 - delay])
        if abs(e[-1]) > 1e6:
            return True
    return max(map(abs, e[-50:])) > 1.0


VARIANTS = [
    ("A naive: act every tick, gain 1", dict(gain=1.0, every=1, dead_band=False)),
    ("B low gain: every tick, gain 1/(3(D+1))", dict(gain=1 / (3 * (DELAY + 1)), every=1, dead_band=True)),
    ("C wait for effect: every D+1 ticks, gain 1", dict(gain=1.0, every=DELAY + 1, dead_band=True)),
]


def main(argv):
    rows = [(name, run(**kw)) for name, kw in VARIANTS]
    print(f"| {'variant':<43} | settled after | in band | workers min..max | moves |")
    print(f"|{'-' * 45}|{'-' * 15}|{'-' * 9}|{'-' * 18}|{'-' * 7}|")
    for name, r in rows:
        settled = "never" if r["settled"] is None else f"{r['settled']} ticks"
        print(f"| {name:<43} | {settled:>13} | {r['in_band']:>7.0%} | "
              f"{r['low']:>7}..{r['peak']:<7} | {r['moves']:>5} |")
    if "--trace" in argv:
        for name, r in rows:
            print(f"\n{name}\n  workers: {' '.join(map(str, r['workers'][STEP_AT - 2:STEP_AT + 50]))}")
    if "--check" in argv:
        for d in range(9):  # exact stability ceiling, and the approximation quoted in SKILL.md
            exact = 2 * math.cos(math.pi * d / (2 * d + 1))
            assert not grows(exact * 0.98, d) and grows(exact * 1.02, d), d
            assert d == 0 or abs(math.pi / (2 * d + 1) / exact - 1) < 0.05, d
            assert 1 / (3 * (d + 1)) < exact / 2, d
        for seed in range(50):
            a, b, c = (run(**kw, seed=seed) for _, kw in VARIANTS)
            assert a["settled"] is None and a["peak"] == HI, seed
            assert b["settled"] is not None and c["settled"] is not None, seed
            assert c["settled"] < b["settled"], seed
        print("\ncheck ok: stability ceiling for D=0..8; A never settles, C settles before B (50 seeds)")


if __name__ == "__main__":
    main(sys.argv[1:])
