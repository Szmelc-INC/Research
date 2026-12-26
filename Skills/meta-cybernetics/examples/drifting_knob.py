#!/usr/bin/env python3
"""Worked example: a loop that tunes a loop, on a system whose knob keeps changing strength.

Lower loop: 25 steps per episode, knob += GAIN * error / believed_effect, sensor one step late and noisy;
            a guard halves the step whenever the error outgrows its start.
Drift:      the true effect of the knob jumps every 15 episodes (somewhere in 1/4..4); the belief starts at 1.
Upper loop: compares the effect the lower loop logged with the effect it believed, and corrects the belief,
            once per episode or at every step.

  python3 -I drifting_knob.py          print the comparison table
  python3 -I drifting_knob.py --trace  also print the meta-log of the gated loop
  python3 -I drifting_knob.py --check  verify the claims made in drifting-knob.md and SKILL.md
"""
import math
import random
import statistics as st
import sys

EPISODES, STEPS, REGIME = 60, 25, 15
GAIN, NOISE = 0.3, 0.02          # NOISE is relative to a typical starting error of 1
BAND, BLOWN = 0.10, 50.0         # settled = |true error| in the band to the end; error is capped at BLOWN
GATE = math.log(1.25)            # ignore an effect ratio closer to 1 than this


def clip(x, lo, hi):
    return min(hi, max(lo, x))


def fitted_ratio(moves, changes):
    """Least-squares observed change per predicted change; None if the log cannot tell."""
    power = sum(m * m for m in moves)
    if power < (10 * NOISE) ** 2:
        return None
    return clip(sum(m * c for m, c in zip(moves, changes)) / power, 0.05, 20)


def run(meta, seed, drift=True, gain=GAIN, guard=True):
    """meta: none | hasty, matched (every step) | gated (every episode) | third (gated + a loop on the meta-gain)"""
    world, noise = random.Random(seed), random.Random(seed + 10_000)
    effect, belief, meta_gain, last = 1.0, 1.0, 1.0, 0.0
    costs, settled, log = [], [], []
    for ep in range(EPISODES):
        if drift and ep and ep % REGIME == 0:
            effect = 4 ** world.uniform(-1, 1)
        error = world.choice([-1, 1]) * world.uniform(0.5, 1.5)
        true, moves, seen, believed = [error], [], [], []       # moves = predicted change of the error, per step
        brake, limit = 1.0, None
        for t in range(STEPS):
            seen.append(true[max(0, t - 1)] + noise.gauss(0, NOISE))
            if meta == "hasty" and t >= 1:        # blames the last move, whose effect is not visible yet
                r = fitted_ratio(moves[-1:], [seen[-1] - seen[-2]])
                if r:
                    belief = clip(belief * r, 0.01, 100)
            if meta == "matched" and t >= 2:      # blames the move that this change really contains
                r = fitted_ratio(moves[-2:-1], [seen[-1] - seen[-2]])
                if r:
                    belief = clip(believed[-2] * r, 0.01, 100)
            limit = limit or 1.5 * abs(seen[0])
            if guard and abs(seen[-1]) > limit:   # fast guard, part of the lower loop: retreat now, learn later
                brake, limit = brake / 2, abs(seen[-1])
            step = brake * gain * seen[-1] / belief
            moves.append(-step * belief)
            believed.append(belief)
            true.append(clip(true[-1] - effect * step, -BLOWN, BLOWN))
        cost = sum(map(abs, true[1:])) / STEPS
        inside = [abs(e) <= BAND for e in true[1:]]
        costs.append(cost)
        settled.append(all(inside[-5:]))
        if meta in ("gated", "third"):
            # the reading at step t+2 is the first that contains the move made at step t
            ratio = fitted_ratio(moves[:-2], [b - a for a, b in zip(seen[1:], seen[2:])])
            act = ratio is not None and abs(math.log(ratio)) > GATE
            log.append((ep, belief, effect, ratio, cost, act))
            if act:
                now = math.log(ratio)
                if meta == "third" and last:
                    meta_gain = clip(meta_gain * (1.2 if now * last > 0 else 0.5), 0.1, 2)
                last = now
                belief = clip(belief * ratio ** meta_gain, 0.01, 100)
    return {"cost": st.mean(costs), "settled": st.mean(settled), "log": log,
            "changes": sum(row[5] for row in log)}


def arm(meta, seeds, drift, gain=GAIN, guard=True):
    return [run(meta, s, drift, gain, guard) for s in seeds]


def cost(rs):
    return st.mean(r["cost"] for r in rs)


def best_fixed(drift):
    """Best constant gain in hindsight, tuned on seeds that the table does not use."""
    return min((0.05 * 1.25 ** k for k in range(14)), key=lambda g: cost(arm("none", range(1000, 1100), drift, g)))


def table(drift, seeds):
    g = best_fixed(drift)
    return {"A frozen loop": arm("none", seeds, drift),
            f"B best fixed gain in hindsight ({g:.2f})": arm("none", seeds, drift, g),
            "C every step, blames the latest move": arm("hasty", seeds, drift),
            "D gated: retune once per episode": arm("gated", seeds, drift),
            "E = D + third level on the meta-gain": arm("third", seeds, drift),
            "F = D without the fast guard": arm("gated", seeds, drift, guard=False),
            "G every step, matched to the visible move": arm("matched", seeds, drift)}


def paired(a, b):
    d = [x["cost"] - y["cost"] for x, y in zip(a, b)]
    return st.mean(d), st.stdev(d) / math.sqrt(len(d))


def main(argv):
    seeds, results = range(200), {}
    for drift in (True, False):
        results[drift] = rows = table(drift, seeds)
        base = rows["A frozen loop"]
        print(f"\n{'The knob changes strength every 15 episodes' if drift else 'Nothing drifts'}\n")
        print(f"| {'arm':<42} | mean error | vs A (± 2 SE)     | episodes settled | meta-changes |")
        print(f"|{'-' * 44}|{'-' * 12}|{'-' * 19}|{'-' * 18}|{'-' * 14}|")
        for name, rs in rows.items():
            d, se = paired(rs, base)
            print(f"| {name:<42} | {cost(rs):>10.3f} | {d:>+8.3f} ± {2 * se:<6.3f} | "
                  f"{st.mean(r['settled'] for r in rs):>16.0%} | {'-' if name[0] in 'CG' else format(st.mean(r['changes'] for r in rs), '.1f'):>12} |")
    if "--trace" in argv:
        print("\nepisode | believed effect | true effect | observed/predicted | mean error | decision")
        for ep, b, e, r, c, act in run("gated", 3)["log"]:
            print(f"{ep} | {b:.2f} | {e:.2f} | {'-' if r is None else f'{r:.2f}'} | {c:.3f} | {'retune' if act else 'hold'}")
    if "--check" in argv:
        a, b, c, d, e, f, g = results[True].values()
        a0, b0, c0, d0, e0, f0, g0 = results[False].values()

        def better(x, y):
            m, se = paired(x, y)
            return m < -3 * se
        assert better(d, a) and better(d, b), "gated beats frozen and the best fixed gain under drift"
        assert better(a, c) and better(a0, c0), "blaming a move that is not visible yet is worse than no meta-loop at all"
        assert not better(e, d) and not better(e0, d0), "a third level does not pay"
        assert better(g, d), "every step is fine, even slightly better, when matched to the visible move"
        assert not better(g0, d0) and not better(d0, g0), "without drift the two speeds tie"
        assert better(d, f), "the fast guard belongs in the lower loop"
        assert not better(d0, a0), "without drift the gated loop does not help"
        print("\ncheck ok: 200 paired seeds, all differences beyond 3 standard errors where claimed")


if __name__ == "__main__":
    main(sys.argv[1:])
