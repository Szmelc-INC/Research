#!/usr/bin/env python3
"""Ladder 1: from a linear scan to a two-level learned index, one mechanism at a time.

Problem (fixed): given a key, return its position in the key set, or None if it is absent.
Metric: probes per lookup = every key, table or model entry that a lookup reads (lower is better).
Guard:  every answer is correct, for present and absent keys.
Cost:   extra words stored next to the keys.

    python3 -I learned_index.py            print the ladder, the ablation and the confirmation
    python3 -I learned_index.py --check    repeat on other key sets and assert the conclusions
"""
import argparse
import math
import random
import statistics as st

N, BUCKETS = 50_000, 4096
MIN_GAIN = 0.05  # a mechanism must cut probes by 5 % ...
Z = 2.0          # ... and by more than 2 standard errors of the paired difference


def make_keys(rng):
    """Skewed (lognormal) unique integer keys: dense at the bottom, a long sparse tail."""
    keys = set()
    while len(keys) < N:
        keys.add(int(rng.lognormvariate(0, 1) * 1e9))
    return list(keys)


def make_queries(keys, rng, n):
    """Half present, half absent (a present key + 1 that is not itself a key)."""
    present, out = set(keys), []
    while len(out) < n:
        k = rng.choice(keys)
        out.append(k if len(out) % 2 else k + 1)
        if len(out) % 2 and out[-1] in present:
            out.pop()
    return out


def fit(xs, y0):
    """Least-squares line through (xs[i], y0 + i)."""
    n = len(xs)
    if n < 2:
        return 0.0, float(y0)
    mx, my = sum(xs) / n, y0 + (n - 1) / 2
    var = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y0 + i - my) for i, x in enumerate(xs)) / var
    return slope, my - slope * mx


class Index:
    """Switchable mechanisms: sort, root (linear bucket router), leaf (line per bucket or one global line),
    cache (hot-key table)."""

    def __init__(self, keys, mechanisms):
        self.on = set(mechanisms)
        self.keys = sorted(keys) if "sort" in self.on else list(keys)
        self.words, self.probes = 0, 0
        k = self.keys
        if "root" in self.on:
            self.lo_key, self.width = k[0], (k[-1] - k[0]) / BUCKETS + 1e-9
            self.start = [0] * (BUCKETS + 1)
            for key in k:
                self.start[self.bucket(key) + 1] += 1
            for i in range(BUCKETS):
                self.start[i + 1] += self.start[i]
            self.words += BUCKETS + 1
        if "leaf" in self.on:
            spans = ([(self.start[i], self.start[i + 1]) for i in range(BUCKETS)]
                     if "root" in self.on else [(0, len(k))])
            self.lines = [fit(k[a:b], a) for a, b in spans]
            self.words += 2 * len(self.lines)
        if "cache" in self.on:
            self.cache = {}
            self.words += 2 * 1024

    def bucket(self, key):
        return min(BUCKETS - 1, max(0, int((key - self.lo_key) / self.width)))

    def lower_bound(self, key, lo, hi):
        while lo < hi:
            mid = (lo + hi) // 2
            self.probes += 1
            if self.keys[mid] < key:
                lo = mid + 1
            else:
                hi = mid
        return lo

    def gallop(self, key, guess, lo, hi):
        """Double the step away from the guess until the key is bracketed; correct for any guess."""
        if lo >= hi:
            return lo
        guess, step = min(hi - 1, max(lo, guess)), 1
        self.probes += 1
        if self.keys[guess] < key:
            a = guess + 1
            while guess + step < hi:
                self.probes += 1
                if self.keys[guess + step] >= key:
                    return self.lower_bound(key, a, guess + step)
                a, step = guess + step + 1, step * 2
            return self.lower_bound(key, a, hi)
        b = guess
        while guess - step >= lo:
            self.probes += 1
            if self.keys[guess - step] < key:
                return self.lower_bound(key, guess - step + 1, b)
            b, step = guess - step, step * 2
        return self.lower_bound(key, lo, b)

    def find(self, key):
        if "cache" in self.on:
            self.probes += 1
            slot = key % 1024
            if self.cache.get(slot, (None, None))[0] == key:
                return self.cache[slot][1]
            pos = self.search(key)
            self.cache[slot] = (key, pos)
            return pos
        return self.search(key)

    def search(self, key):
        if "sort" not in self.on:
            for i, k in enumerate(self.keys):
                self.probes += 1
                if k == key:
                    return i
            return None
        lo, hi, b = 0, len(self.keys), 0
        if "root" in self.on:
            b = self.bucket(key)
            lo, hi = self.start[b], self.start[b + 1]
            self.probes += 2
        if "leaf" in self.on and lo < hi:
            slope, icept = self.lines[b]
            self.probes += 2
            pos = self.gallop(key, int(slope * key + icept), lo, hi)
        else:
            pos = self.lower_bound(key, lo, hi)
        if pos < len(self.keys):
            self.probes += 1
            if self.keys[pos] == key:
                return pos
        return None


def measure(keys, mechanisms, queries):
    """Probes per query (a list, so that two variants can be compared query by query) + guard + cost."""
    idx = Index(keys, mechanisms)
    truth = {k: i for i, k in enumerate(idx.keys)}
    probes, wrong = [], 0
    for q in queries:
        idx.probes = 0
        wrong += idx.find(q) != truth.get(q)
        probes.append(idx.probes)
    return probes, wrong, idx.words


def decide(best, cand, wrong):
    """Paired rule, fixed before the first run."""
    diff = [c - b for b, c in zip(best, cand)]
    mean, se = st.fmean(diff), st.stdev(diff) / math.sqrt(len(diff))
    keep = wrong == 0 and -mean > Z * se and -mean > MIN_GAIN * st.fmean(best)
    return keep, mean, se


CANDIDATES = [  # (mechanism, why it is next)
    ("sort", "a scan reads everything; order lets us halve"),
    ("leaf", "predict the position with one line, then gallop"),
    ("root", "one line misses the skew; route to a bucket first"),
    ("leaf", "retry: inside a bucket the keys are nearly linear"),
    ("cache", "remember recent answers"),
]


def ladder(seed, n_queries=400, show=False):
    rng = random.Random(seed)
    keys = make_keys(rng)
    dev, test = make_queries(keys, rng, n_queries), make_queries(keys, rng, n_queries)
    stack, log = [], []
    best, wrong, words = measure(keys, stack, dev)
    if show:
        print("| step | one mechanism | why | probes | Δ vs best ± SE | words | wrong | decision |")
        print("|---|---|---|---|---|---|---|---|")
        print(f"| 0 | linear scan | dumbest thing that works | {st.fmean(best):.1f} | | {words} | {wrong} | baseline |")
    for step, (mech, why) in enumerate(CANDIDATES, 1):
        cand, wrong, words = measure(keys, stack + [mech], dev)
        keep, mean, se = decide(best, cand, wrong)
        log.append((mech, keep))
        if show:
            print(f"| {step} | + {mech} | {why} | {st.fmean(cand):.1f} | {mean:+.1f} ± {se:.1f} | {words} "
                  f"| {wrong} | {'keep' if keep else 'revert'} |")
        if keep:
            stack, best = stack + [mech], cand
    if show:
        print(f"\nFinal stack: {' + '.join(stack)}\n\n| ablation on dev | probes | Δ vs full |\n|---|---|---|")
    ablation = {}
    for mech in stack:
        rest = [m for m in stack if m != mech]
        if mech == "sort":
            continue  # everything above it needs sorted keys
        cand, _, _ = measure(keys, rest, dev)
        ablation[mech] = st.fmean(cand) - st.fmean(best)
        if show:
            print(f"| − {mech} | {st.fmean(cand):.1f} | {ablation[mech]:+.1f} |")
    base, _, _ = measure(keys, ["sort"], test)
    final, wrong, _ = measure(keys, stack, test)
    if show:
        print(f"\nHeld-out queries, used once: binary search {st.fmean(base):.1f} → final {st.fmean(final):.1f} "
              f"probes, {wrong} wrong")
    return log, stack, ablation, st.fmean(base), st.fmean(final), wrong


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    if not a.check:
        ladder(a.seed, show=True)
        return
    want = [("sort", True), ("leaf", False), ("root", True), ("leaf", True), ("cache", False)]
    for seed in range(1, 6):
        log, _, ablation, base, final, wrong = ladder(seed, 120)
        assert log == want, (seed, log)
        assert wrong == 0 and final < 0.65 * base and min(ablation.values()) > 0, (seed, base, final, ablation)
    print("check ok: same five decisions on 5 key sets, 0 wrong answers, no dead mechanism in the final stack")


if __name__ == "__main__":
    main()
