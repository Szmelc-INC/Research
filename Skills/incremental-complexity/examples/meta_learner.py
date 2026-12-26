#!/usr/bin/env python3
"""Ladder 2: from "predict the mean" to a meta-learner, one mechanism at a time (needs numpy).

Problem (fixed): a new task is an unknown sine wave (random amplitude and phase). See 10 noisy points of it,
then predict the rest of the wave.
Metric: mean squared error on 50 unseen points per task, averaged over tasks (lower is better).
Cost:   seconds of training before the first task arrives, and gradient steps per task.

    python3 -I meta_learner.py            print the ladder, the ablation and the confirmation (~1 min)
    python3 -I meta_learner.py --check    repeat with other seeds and assert the conclusions
"""
import argparse
import os
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # small matrices: threads only slow it down
import numpy as np  # noqa: E402

K, QUERY, NOISE = 10, 50, 0.1
MIN_GAIN, Z = 0.05, 2.0  # keep only if the error falls by 5 % and by 2 standard errors (paired by task)


def tasks(rng, n):
    amp, phase = rng.uniform(0.1, 5, (n, 1)), rng.uniform(0, np.pi, (n, 1))
    x = rng.uniform(-5, 5, (n, K + QUERY))
    y = amp * np.sin(x + phase)
    ys = y[:, :K] + rng.normal(0, NOISE, (n, K))
    return x[:, :K, None], ys[..., None], x[:, K:, None], y[:, K:, None]


def err(pred, yq):
    return ((pred - yq) ** 2).mean(axis=(1, 2))  # one number per task, so variants can be paired


# --- rungs 0 and 1: closed form ---------------------------------------------------------------------------

def predict_mean(xs, ys, xq):
    return np.repeat(ys.mean(1, keepdims=True), xq.shape[1], 1)


def lstsq(features, xs, ys, xq, ridge=1e-2):
    a, b = features(xs), features(xq)
    w = np.linalg.solve(np.swapaxes(a, 1, 2) @ a + ridge * np.eye(a.shape[2]), np.swapaxes(a, 1, 2) @ ys)
    return b @ w


def line(x):
    return np.concatenate([x, np.ones_like(x)], 2)


def sine(x):  # the ceiling: A*sin(x+p) is linear in sin(x), cos(x)
    return np.concatenate([np.sin(x), np.cos(x)], 2)


# --- rungs 2+: a small MLP, trained for every task in parallel ----------------------------------------------

def init(rng, width):
    sizes = [1, width, width, 1]
    return [p for a, b in zip(sizes, sizes[1:])
            for p in (rng.normal(0, np.sqrt(1 / a), (a, b)), np.zeros((1, b)))]


def tile(params, n):
    return [np.repeat(p[None], n, 0) for p in params]


def forward(p, x):
    h1 = np.tanh(x @ p[0] + p[1])
    h2 = np.tanh(h1 @ p[2] + p[3])
    return h1, h2, h2 @ p[4] + p[5]


def adapt(p, x, y, lr, steps):
    """Plain gradient descent on the support points; p has a leading task axis."""
    p = [q.copy() for q in p]
    for _ in range(steps):
        h1, h2, out = forward(p, x)
        d3 = 2 * (out - y) / x.shape[1]
        d2 = d3 @ np.swapaxes(p[4], 1, 2) * (1 - h2 ** 2)
        d1 = d2 @ np.swapaxes(p[2], 1, 2) * (1 - h1 ** 2)
        for i, (inp, d) in enumerate(((x, d1), (h1, d2), (h2, d3))):
            p[2 * i] -= lr * np.swapaxes(inp, 1, 2) @ d
            p[2 * i + 1] -= lr * d.sum(1, keepdims=True)
    return p


def mlp(params, xs, ys, xq, lr, steps):
    return forward(adapt(tile(params, len(xs)), xs, ys, lr, steps), xq)[2]


def reptile(rng, params, lr, steps, iters, batch=10):
    """Reptile (Nichol et al. 2018): move the shared start towards the weights each task ends up with."""
    params = [p.copy() for p in params]
    for i in range(iters):
        xs, ys, _, _ = tasks(rng, batch)
        done = adapt(tile(params, batch), xs, ys, lr, steps)
        rate = 1 - i / iters
        for p, q in zip(params, done):
            p += rate * (q.mean(0) - p)
    return params


# --- the cheap rival: smooth between the points, no training at all --------------------------------------------

def kernel(xs, ys, xq, length):
    def k(a, b):
        return 9 * np.exp(-(a - np.swapaxes(b, 1, 2)) ** 2 / (2 * length ** 2))
    return k(xq, xs) @ np.linalg.solve(k(xs, xs) + NOISE ** 2 * np.eye(xs.shape[1]), ys)


# --- the ladder ---------------------------------------------------------------------------------------------

STEPS, ITERS, LRS, LENGTHS = 100, 3000, (0.01, 0.02), (1.0, 2.0)  # every tuned rung gets two settings


def tuned(build, settings, dev):
    """Same tuning budget for everyone: build(setting) -> predictor, best one on the dev tasks."""
    xs, ys, xq, yq = dev
    made = [build(s) for s in settings]
    return min(made, key=lambda f: err(f(xs, ys, xq), yq).mean())


def make(name, seed, dev):
    rng = np.random.default_rng([seed, 7])
    if name == "mean":
        return predict_mean
    if name == "line":
        return lambda xs, ys, xq: lstsq(line, xs, ys, xq)
    if name == "sine":
        return lambda xs, ys, xq: lstsq(sine, xs, ys, xq)
    if name == "kernel":
        return tuned(lambda s: lambda xs, ys, xq: kernel(xs, ys, xq, s), LENGTHS, dev)
    start = init(rng, 80 if name == "wide" else 40)

    def build(lr):
        p = reptile(np.random.default_rng([seed, 8]), start, lr, 10, ITERS) if name == "reptile" else start
        return lambda xs, ys, xq: mlp(p, xs, ys, xq, lr, STEPS)
    return tuned(build, LRS, dev)


def decide(best, cand):
    diff = cand - best
    mean, se = diff.mean(), diff.std(ddof=1) / np.sqrt(len(diff))
    return -mean > Z * se and -mean > MIN_GAIN * best.mean(), mean, se


CANDIDATES = [  # (mechanism, why it is next)
    ("line", "use x at all"),
    ("mlp", "the targets bend; a line cannot"),
    ("wide", "tempting: twice the width"),
    ("reptile", "10 points are too few to learn 'sine' from scratch; learn the start from other tasks"),
]


def ladder(seed, show=False):
    rng = np.random.default_rng(seed)
    dev, test = tasks(rng, 300), tasks(rng, 300)
    say = print if show else (lambda *_: None)
    model, name = make("mean", seed, dev), "mean"
    best, log = err(model(*dev[:3]), dev[3]), {}
    say("| step | one mechanism | why | MSE | Δ vs best ± SE | training | decision |\n|---|---|---|---|---|---|---|")
    say(f"| 0 | mean | dumbest thing that works | {best.mean():.3f} | | none | baseline |")
    for i, (mech, why) in enumerate(CANDIDATES, 1):
        t = time.perf_counter()
        cand_model = make(mech, seed, dev)
        took = time.perf_counter() - t
        cand = err(cand_model(*dev[:3]), dev[3])
        log[mech], mean, se = decide(best, cand)
        cost = f"{took:.0f} s" if mech == "reptile" else "none"
        say(f"| {i} | {mech} | {why} | {cand.mean():.3f} | {mean:+.3f} ± {se:.3f} | {cost} "
            f"| {'keep' if log[mech] else 'revert'} |")
        if log[mech]:
            model, name, best = cand_model, mech, cand
    say(f"\nFinal: {name}. Held-out tasks, used once:\n\n| variant | MSE |\n|---|---|")
    final = {}
    for label, m in (("mean", "mean"), ("mlp (= final − learned start)", "mlp"), ("final", None),
                     ("rival: kernel smoother, no training", "kernel"), ("ceiling: told it is a sine", "sine")):
        f = model if m is None else make(m, seed, dev)
        final[m or "final"] = err(f(*test[:3]), test[3])
        say(f"| {label} | {final[m or 'final'].mean():.3f} |")
    _, gap, se = decide(final["final"], final["kernel"])
    say(f"\nRival − final: {gap:+.3f} ± {se:.3f}")
    return log, {k: float(v.mean()) for k, v in final.items()}, (float(gap), float(se))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    if not a.check:
        ladder(a.seed, show=True)
        return
    from multiprocessing import Pool
    with Pool(4) as pool:
        for log, mse, (gap, se) in pool.map(ladder, range(1, 5)):
            assert log == {"line": False, "mlp": True, "wide": False, "reptile": True}, log
            assert mse["final"] < 0.2 * mse["mlp"], mse      # the learned start is what helps
            assert gap < Z * se, (gap, se)                   # the untrained rival is not worse
            assert mse["sine"] < 0.05 * mse["final"], mse    # known structure beats both
    print("check ok: same four decisions for 4 seeds; the kernel rival is never significantly worse than the meta-learner")


if __name__ == "__main__":
    main()
