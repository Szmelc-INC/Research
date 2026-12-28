"""Watch a medium over time and forecast it with honest uncertainty: a ladder from "nothing happens" to a learned model.

Every rung watches a flow (allowance burnt per step, water per year) through its running total and answers the same
question: how much more will have flowed h steps from now? The answer is a set of quantiles at ``TAUS``, so all rungs
share one score. Contract: ``fit(windows, horizons)`` once on the past, ``update(total, k, level)`` when a reading
arrives k steps after the last one (``total`` is NaN across a gap between windows), then ``quantiles()`` with one row
per horizon. ``evaluate`` runs the comparison; notes/forecasting.md has the results.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

from .deadtime import discrete_gain_limit

TAUS = np.arange(1, 20) / 20
Z = np.array([NormalDist().inv_cdf(t) for t in TAUS])

# Annual flow of the Nile at Aswan, 1871-1970, 10^8 m^3 (Cobb 1978, Biometrika 65:243-251; public domain).
NILE = (
    1120, 1160, 963, 1210, 1160, 1160, 813, 1230, 1370, 1140, 995, 935, 1110, 994, 1020, 960, 1180, 799, 958, 1140,
    1100, 1210, 1150, 1250, 1260, 1220, 1030, 1100, 774, 840, 874, 694, 940, 833, 701, 916, 692, 1020, 1050, 969,
    831, 726, 456, 824, 702, 1120, 1100, 832, 764, 821, 768, 845, 864, 862, 698, 845, 744, 796, 1040, 759,
    781, 865, 845, 944, 984, 897, 822, 1010, 771, 676, 649, 846, 812, 742, 801, 1040, 860, 874, 848, 890,
    744, 749, 838, 1050, 918, 986, 797, 923, 975, 815, 1020, 906, 901, 1170, 912, 746, 919, 718, 714, 740,
)


@dataclass(frozen=True)
class Window:
    """Running total per step from a reset on; NaN = no reading. ``gap`` = unseen steps since the previous window."""

    level: np.ndarray
    gap: int = 0


def flows(windows: Sequence[Window]) -> list[tuple[float, int, float]]:
    """The readings in order as (total, k, level); a new window starts with total = NaN."""
    out = []
    for w in windows:
        seen = np.flatnonzero(~np.isnan(w.level))
        for j, i in enumerate(seen):
            first = j == 0
            out.append((math.nan if first else float(w.level[i] - w.level[seen[j - 1]]),
                        w.gap + int(i) if first else int(i - seen[j - 1]), float(w.level[i])))
    return out


def sums(windows: Sequence[Window], h: int) -> np.ndarray:
    """All observed h-step increments."""
    d = np.concatenate([w.level[h:] - w.level[:-h] for w in windows if len(w.level) > h] or [np.zeros(0)])
    return d[~np.isnan(d)]


def flow_unit(windows: Sequence[Window]) -> float:
    """Size of one "packet", so that flow / unit has about the variance of a Poisson count (local variance / mean)."""
    x = np.concatenate([np.diff(w.level) for w in windows])
    jumps = np.diff(x)
    return float(max(np.nanmean(jumps ** 2) / 2 / max(np.nanmean(x), 1e-12), 1e-9))


class Persistence:
    """Rung 0: nothing more will flow."""

    def fit(self, windows: Sequence[Window], horizons: Sequence[int]) -> None:
        self.horizons = tuple(horizons)

    def update(self, total: float, k: int, level: float) -> None:
        pass

    def quantiles(self) -> np.ndarray:
        return np.zeros((len(self.horizons), len(TAUS)))


class Climatology(Persistence):
    """Rung 1: the future looks like the average past, whatever happens now."""

    def fit(self, windows: Sequence[Window], horizons: Sequence[int]) -> None:
        super().fit(windows, horizons)
        self.table = np.array([np.quantile(sums(windows, h), TAUS) for h in horizons])

    def quantiles(self) -> np.ndarray:
        return self.table


class Tuned(Persistence):
    """Base for rungs with a small grid of settings, chosen by the score on the training windows."""

    grid: tuple[tuple[float, ...], ...] = ()

    def fit(self, windows: Sequence[Window], horizons: Sequence[int]) -> None:
        super().fit(windows, horizons)
        self.prepare(windows)
        scores = []
        for setting in self.grid:
            self.start(*setting)
            scores.append(np.mean([row.crps for row in run(self, windows, horizons)]))
        self.setting = self.grid[int(np.argmin(scores))]
        self.start(*self.setting)

    def prepare(self, windows: Sequence[Window]) -> None:
        x = np.concatenate([np.diff(w.level) for w in windows])
        self.mean0, self.var0 = float(np.nanmean(x)), float(np.nanvar(x))

    def start(self, *setting: float) -> None:
        raise NotImplementedError


class EWMA(Tuned):
    """Rung 2: exponentially weighted mean and variance; the coming steps count as independent."""

    grid = tuple((a,) for a in (0.05, 0.1, 0.2, 0.35, 0.5))

    def start(self, alpha: float) -> None:
        self.alpha, self.m, self.v = alpha, self.mean0, self.var0

    def update(self, total: float, k: int, level: float) -> None:
        if math.isnan(total):
            return
        for _ in range(k):
            err = total / k - self.m
            self.m += self.alpha * err
            self.v = (1 - self.alpha) * (self.v + self.alpha * err * err)

    def quantiles(self) -> np.ndarray:
        return np.array([h * self.m + math.sqrt(h * self.v) * Z for h in self.horizons])


def negative_binomial_quantiles(a: float, b: float, exposure: float, taus: np.ndarray = TAUS) -> np.ndarray:
    """Quantiles of N | rate ~ Poisson(exposure * rate), rate ~ Gamma(a, b), in counts.

    The predictive law of the conjugate update: mean a e / b, variance mean * (1 + e / b).
    """
    p = exposure / (b + exposure)
    mean = a * exposure / b
    top = int(mean + 12 * math.sqrt(mean * (1 + exposure / b)) + 30)
    n = np.arange(1, top)
    logp = a * math.log1p(-p) + np.concatenate([[0.0], np.cumsum(np.log((n - 1 + a) / n) + math.log(p))])
    return np.searchsorted(np.cumsum(np.exp(logp)), taus).astype(float)


class GammaPoisson(Tuned):
    """Rung 3: Bayes. Gamma belief about the rate, Poisson packets; ``keep`` < 1 forgets old evidence each step."""

    grid = tuple((keep,) for keep in (0.5, 0.7, 0.85, 0.93, 0.97))

    def prepare(self, windows: Sequence[Window]) -> None:
        super().prepare(windows)
        self.unit = flow_unit(windows)

    def start(self, keep: float) -> None:
        self.keep, self.a0, self.b0 = keep, max(self.mean0 / self.unit, 1e-6), 1.0     # prior worth one step
        self.a, self.b = self.a0, self.b0

    def update(self, total: float, k: int, level: float) -> None:
        for _ in range(k if not math.isnan(total) else min(k, 500)):
            self.a = self.keep * self.a + (1 - self.keep) * self.a0
            self.b = self.keep * self.b + (1 - self.keep) * self.b0
            if not math.isnan(total):
                self.a += max(total, 0.0) / k / self.unit
                self.b += 1

    def quantiles(self) -> np.ndarray:
        return self.unit * np.array([negative_binomial_quantiles(self.a, self.b, h) for h in self.horizons])


class Kalman(Persistence):
    """Rung 4: state [level, rate]. The rate drifts, the level collects it, the sensor reads the level.

    level' = level + rate + N(0, r),  rate' = mean + phi (rate - mean) + N(0, q),  reading = level + N(0, v).
    ``r`` is real flow, ``v`` is sensor error (rounding): only the first one accumulates. ``phi`` = 1 is the local-level
    model for the flow. Parameters by maximum likelihood.
    """

    def __init__(self, phi: float | None = 1.0, v: float | None = None):
        self.phi_fixed, self.v_fixed = phi, v

    def fit(self, windows: Sequence[Window], horizons: Sequence[int]) -> None:
        super().fit(windows, horizons)
        x = np.concatenate([np.diff(w.level) for w in windows])
        self.mean0, self.var0 = float(np.nanmean(x)), float(np.nanvar(x))
        data = flows(windows)

        def nll(p: np.ndarray) -> float:
            self.start(*self.unpack(p))
            return -sum(self.step(*d) for d in data)

        self.params = self.unpack(minimize(nll, np.array([-3.0, -1.0, -3.0, 2.0])))
        self.start(*self.params)

    def unpack(self, p: np.ndarray) -> tuple[float, float, float, float]:
        q, r, v = (self.var0 * math.exp(min(x, 20.0)) for x in p[:3])
        phi = 1 / (1 + math.exp(-p[3])) if self.phi_fixed is None else self.phi_fixed
        return q, r, v if self.v_fixed is None else self.v_fixed, phi

    def start(self, q: float, r: float, v: float, phi: float) -> None:
        self.q, self.r, self.v, self.phi = q, r, v, phi
        self.level, self.rate, self.pll, self.plr, self.prr = 0.0, self.mean0, v, 0.0, 10 * self.var0

    def predict(self) -> None:
        f = self.phi
        self.level += self.rate
        self.rate = self.mean0 + f * (self.rate - self.mean0)
        self.pll, self.plr, self.prr = (self.pll + 2 * self.plr + self.prr + self.r, f * (self.plr + self.prr),
                                        f * f * self.prr + self.q)

    def step(self, total: float, k: int, level: float) -> float:
        """One reading; returns its log likelihood."""
        if math.isnan(total):
            for _ in range(min(k, 500)):
                self.predict()
            self.prr = min(self.prr, 10 * self.var0)
            self.level, self.pll, self.plr = level, self.v, 0.0
            return 0.0
        for _ in range(k):
            self.predict()
        s, err = self.pll + self.v, level - self.level
        kl, kr = self.pll / s, self.plr / s
        self.level += kl * err
        self.rate += kr * err
        self.prr -= kr * self.plr
        self.plr *= 1 - kl
        self.pll *= 1 - kl
        self.last = level
        return -0.5 * (math.log(2 * math.pi * s) + err * err / s)

    def update(self, total: float, k: int, level: float) -> None:
        self.step(total, k, level)
        self.last = level

    def moments(self) -> tuple[np.ndarray, np.ndarray]:
        """Mean and variance of the coming readings minus the last one, per horizon."""
        saved = self.level, self.rate, self.pll, self.plr, self.prr
        out = {}
        for h in range(1, max(self.horizons) + 1):
            self.predict()
            out[h] = self.level - self.last, self.pll + self.v
        self.level, self.rate, self.pll, self.plr, self.prr = saved
        m = np.array([out[h] for h in self.horizons])
        return m[:, 0], m[:, 1]

    def quantiles(self) -> np.ndarray:
        mean, var = self.moments()
        return mean[:, None] + np.sqrt(var)[:, None] * Z


def minimize(f: Callable[[np.ndarray], float], x: np.ndarray, step: float = 2.0, tol: float = 0.02) -> np.ndarray:
    """Coordinate search: move while it helps, halve the step when nothing does."""
    x, best = np.array(x, dtype=float), f(x)
    while step > tol:
        improved = False
        for i in range(len(x)):
            for d in (step, -step):
                y = x.copy()
                y[i] += d
                fy = f(y)
                if fy < best - 1e-9:
                    x, best, improved = y, fy, True
                    break
        step = step if improved else step / 2
    return x


class HMM(Persistence):
    """Rung 5a: the medium switches between a few hidden regimes (idle, work, swarm), each with its own Poisson rate.

    Baum-Welch fits it, the forward filter tracks the belief, and the law of the coming total is exact: a dynamic
    programme over (regime, packets so far).
    """

    def __init__(self, states: int = 3):
        self.states = states

    def fit(self, windows: Sequence[Window], horizons: Sequence[int]) -> None:
        super().fit(windows, horizons)
        self.unit = flow_unit(windows)
        obs = []                       # (count or NaN, steps)
        for total, k, _ in flows(windows):
            obs += [(math.nan, k)] if math.isnan(total) else [(max(total, 0.0) / k / self.unit, 1)] * k
        c = np.array([o[0] for o in obs])
        good = c[~np.isnan(c)]
        n = self.states
        self.rates = np.maximum(np.quantile(good, (np.arange(n) + 0.5) / n), 0.02) * np.linspace(0.5, 1.5, n) + 0.01
        self.trans = np.full((n, n), 0.1 / max(n - 1, 1)) + np.eye(n) * (0.9 - 0.1 / max(n - 1, 1))
        self.trans /= self.trans.sum(1, keepdims=True)
        for _ in range(40):
            self.baum_welch(obs, c)
        self.belief = self.stationary()
        self.build_tables()

    def stationary(self) -> np.ndarray:
        return np.linalg.matrix_power(self.trans, 4096)[0]

    def likelihood(self, count: float) -> np.ndarray:
        logp = count * np.log(self.rates) - self.rates
        return np.exp(logp - logp.max())

    def baum_welch(self, obs: list[tuple[float, int]], c: np.ndarray) -> None:
        n, steps = self.states, len(obs)
        like = np.array([np.ones(n) if math.isnan(o[0]) else self.likelihood(o[0]) for o in obs])
        moves = [self.trans if o[1] == 1 else np.linalg.matrix_power(self.trans, o[1]) for o in obs]
        fwd, bwd = np.zeros((steps, n)), np.ones((steps, n))
        p = self.stationary()
        for t in range(steps):
            p = (p @ moves[t]) * like[t]
            p /= p.sum()
            fwd[t] = p
        for t in range(steps - 2, -1, -1):
            b = moves[t + 1] @ (like[t + 1] * bwd[t + 1])
            bwd[t] = b / b.sum()
        post = fwd * bwd
        post /= post.sum(1, keepdims=True)
        pairs = np.full((n, n), 0.5)                          # weak prior: no transition is impossible
        for t in range(1, steps):
            if obs[t][1] == 1:
                xi = fwd[t - 1][:, None] * self.trans * (like[t] * bwd[t])
                pairs += xi / xi.sum()
        ok = ~np.isnan(c)
        self.trans = pairs / pairs.sum(1, keepdims=True)
        self.rates = np.maximum((post[ok] * c[ok, None]).sum(0) / np.maximum(post[ok].sum(0), 1e-9), 1e-3)

    def build_tables(self) -> None:
        """cdf[h][regime now][packets]: exact law of the packets in the next h steps."""
        peak = self.rates.max()
        size = int(peak * max(self.horizons) + 10 * math.sqrt(peak * max(self.horizons)) + 20)
        k = np.arange(size)
        logfact = np.concatenate([[0.0], np.cumsum(np.log(k[1:]))])
        emit = np.exp(k * np.log(self.rates)[:, None] - self.rates[:, None] - logfact)
        spectra = np.fft.rfft(emit, 2 * size, axis=1)
        law = np.zeros((self.states, size))                   # law[s] = packets in the coming j steps, from regime s
        law[:, 0] = 1.0
        self.cdf = {}
        for h in range(1, max(self.horizons) + 1):
            inner = np.fft.irfft(np.fft.rfft(law, 2 * size, axis=1) * spectra, axis=1)[:, :size]
            law = self.trans @ np.maximum(inner, 0.0)
            if h in self.horizons:
                self.cdf[h] = np.cumsum(law, axis=1)

    def update(self, total: float, k: int, level: float) -> None:
        if math.isnan(total):
            self.belief = self.belief @ np.linalg.matrix_power(self.trans, k)
            return
        like = self.likelihood(max(total, 0.0) / k / self.unit)
        for _ in range(k):
            self.belief = (self.belief @ self.trans) * like
            self.belief /= self.belief.sum()

    def quantiles(self) -> np.ndarray:
        return self.unit * np.array([np.searchsorted(self.belief @ self.cdf[h], TAUS) for h in self.horizons])


class Particles(Tuned):
    """Rung 5b: bootstrap particle filter. The log rate wanders continuously, the packets stay Poisson."""

    grid = tuple((phi, s) for phi in (0.9, 0.98) for s in (0.1, 0.25, 0.5, 1.0))

    def __init__(self, n: int = 400, seed: int = 0):
        self.n, self.seed = n, seed

    def prepare(self, windows: Sequence[Window]) -> None:
        super().prepare(windows)
        self.unit = flow_unit(windows)

    def start(self, phi: float, s: float) -> None:
        self.rng, self.phi, self.s = np.random.default_rng(self.seed), phi, s
        self.sd = s / math.sqrt(1 - phi * phi)
        self.mu = math.log(max(self.mean0 / self.unit, 1e-6)) - self.sd ** 2 / 2     # so that E[rate] is the mean
        self.x = self.mu + self.sd * self.rng.standard_normal(self.n)

    def update(self, total: float, k: int, level: float) -> None:
        for _ in range(k if not math.isnan(total) else min(k, 200)):
            self.x = self.mu + self.phi * (self.x - self.mu) + self.s * self.rng.standard_normal(self.n)
            if math.isnan(total):
                continue
            logw = max(total, 0.0) / k / self.unit * self.x - np.exp(np.minimum(self.x, 50))
            w = np.cumsum(np.exp(logw - logw.max()))
            self.x = self.x[np.searchsorted(w, (np.arange(self.n) + self.rng.random()) / self.n * w[-1])]

    def quantiles(self) -> np.ndarray:
        top = max(self.horizons)
        noise = self.rng.standard_normal((top, self.n))
        x, path = self.x, np.empty((top, self.n))
        for j in range(top):
            x = path[j] = self.mu + self.phi * (x - self.mu) + self.s * noise[j]
        total = np.cumsum(self.rng.poisson(np.exp(np.minimum(path, 12))), axis=0)
        return self.unit * np.quantile(total[np.array(self.horizons) - 1], TAUS, axis=1).T


class QuantileRegression(Persistence):
    """Rung 6: learned. Linear quantile regression per horizon on a few summaries of the past (Adam on pinball loss)."""

    spans = (2, 6, 24)

    def __init__(self, steps: int = 1200, rate: float = 0.02):
        self.steps, self.rate = steps, rate

    def reset(self) -> None:
        self.ew, self.idle, self.level = np.full(len(self.spans), self.mean0), 0.0, 0.0

    def update(self, total: float, k: int, level: float) -> None:
        self.level = level
        if math.isnan(total):
            return
        for _ in range(k):
            self.ew += (total / k - self.ew) * 2 / (np.array(self.spans) + 1)
            self.idle = 0.0 if total > 0 else self.idle + 1
        self.idle = min(self.idle, 48.0)

    def features(self) -> np.ndarray:
        return np.array([*self.ew, self.level, self.idle])

    def fit(self, windows: Sequence[Window], horizons: Sequence[int]) -> None:
        super().fit(windows, horizons)
        self.mean0 = float(np.nanmean(np.concatenate([np.diff(w.level) for w in windows])))
        self.reset()
        rows, targets = [], []
        data = iter(flows(windows))
        for w in windows:
            for i in np.flatnonzero(~np.isnan(w.level)):
                self.update(*next(data))
                rows.append(self.features())
                targets.append([w.level[i + h] - w.level[i] if i + h < len(w.level) else np.nan for h in horizons])
        f, y = np.array(rows), np.array(targets)
        self.shift, self.scale = f.mean(0), f.std(0) + 1e-12
        f = np.column_stack([np.ones(len(f)), (f - self.shift) / self.scale])
        self.weights = []
        for j in range(len(horizons)):
            ok = ~np.isnan(y[:, j])
            self.weights.append(self.pinball_fit(f[ok], y[ok, j]))
        self.reset()

    def pinball_fit(self, f: np.ndarray, y: np.ndarray) -> np.ndarray:
        size = y.std() + 1e-12
        w = np.zeros((f.shape[1], len(TAUS)))
        w[0] = np.quantile(y / size, TAUS)
        m, v = np.zeros_like(w), np.zeros_like(w)
        for t in range(1, self.steps + 1):
            grad = f.T @ (((y / size)[:, None] < f @ w) - TAUS) / len(y)
            m, v = 0.9 * m + 0.1 * grad, 0.999 * v + 0.001 * grad ** 2
            w -= self.rate * (1 - t / (self.steps + 1)) * (m / (1 - 0.9 ** t)) / (np.sqrt(v / (1 - 0.999 ** t)) + 1e-8)
        return w * size

    def quantiles(self) -> np.ndarray:
        f = np.concatenate([[1.0], (self.features() - self.shift) / self.scale])
        return np.sort(np.array([f @ w for w in self.weights]), axis=1)


def conformal_gain(h: int) -> float:
    """Gain of the coverage loop for horizon h: the hit or miss of a forecast is only known h steps later.

    That is dead time D = h - 1 in an accumulating loop, stable below ``discrete_gain_limit(D)``; a third of 1 / h keeps
    a margin of more than three.
    """
    gain = 1 / (3 * h)
    assert gain < discrete_gain_limit(h - 1) / 3
    return gain


class Conformal(Persistence):
    """Rung 7: a feedback loop on calibration around any other rung.

    Each quantile gets an offset that integrates its own misses: offset += gain * scale * (miss rate - wished rate).
    Coverage then holds in the long run even when the model inside is wrong (Gibbs & Candès 2021).
    """

    def __init__(self, inner: Persistence):
        self.inner = inner

    def fit(self, windows: Sequence[Window], horizons: Sequence[int]) -> None:
        super().fit(windows, horizons)
        self.inner.fit(windows, horizons)
        self.scale = np.array([sums(windows, h).std() * conformal_gain(h) for h in horizons])
        if not hasattr(self, "offset"):        # a refit of the inner model keeps what the loop has learnt
            self.offset = np.zeros((len(horizons), len(TAUS)))
        self.t, self.pending = 0, {}

    def update(self, total: float, k: int, level: float) -> None:
        self.inner.update(total, k, level)
        self.t, self.level = self.t + k, level
        if math.isnan(total):
            self.pending = {}
        for (due, j) in [key for key in self.pending if key[0] <= self.t]:
            start, q = self.pending.pop((due, j))
            if due == self.t:
                self.offset[j] += self.scale[j] * (TAUS - (level - start <= q + 1e-9))

    def quantiles(self) -> np.ndarray:
        q = np.maximum(self.inner.quantiles() + self.offset, 0.0)
        for j, h in enumerate(self.horizons):       # judged unsorted: each offset must answer for its own quantile
            self.pending[self.t + h, j] = self.level, q[j]
        return np.sort(q, axis=1)


@dataclass(frozen=True)
class Row:
    """One scored forecast."""

    window: int
    h: int
    level: float
    active: bool        # something flowed in the last six steps
    crps: float
    error: float        # |median - outcome|
    in80: bool
    in90: bool
    below: float        # share of quantiles at or above the outcome


def crps(q: np.ndarray, y: float) -> float:
    """Continuous ranked probability score from quantiles: twice the mean pinball loss. For a point it is |q - y|."""
    return float(2 * np.mean(np.where(y >= q, TAUS, TAUS - 1) * (y - q)))


def run(model: Persistence, windows: Sequence[Window], horizons: Sequence[int], cap: float = math.inf,
        score_from: int = 0, first: int = 0) -> list[Row]:
    """Feed the windows to a fitted model and score every forecast whose outcome was read in the same window."""
    rows, data = [], iter(flows(windows))
    for w_id, w in enumerate(windows):
        for i in np.flatnonzero(~np.isnan(w.level)):
            model.update(*next(data))
            due = [j for j, h in enumerate(horizons) if i + h < len(w.level) and not math.isnan(w.level[i + h])]
            if w_id < score_from or not due:
                continue
            now = float(w.level[i])
            q = np.clip(model.quantiles(), 0.0, cap - now)
            past = w.level[max(0, i - 6):i + 1]
            active = bool(np.nanmax(past) > np.nanmin(past))
            for j in due:
                y, e = float(w.level[i + horizons[j]]) - now, 1e-9
                rows.append(Row(first + w_id, horizons[j], now, active, crps(q[j], y), abs(q[j][9] - y),
                                bool(q[j][1] - e <= y <= q[j][17] + e), bool(q[j][0] - e <= y <= q[j][18] + e),
                                float(np.mean(q[j] >= y - e))))
    return rows


def evaluate(make: Callable[[], Persistence], windows: Sequence[Window], horizons: Sequence[int], start: int,
             stop: int | None = None, refit: int = 4, cap: float = math.inf) -> list[Row]:
    """Rolling origin by window: every ``refit`` windows fit on all earlier ones, then forecast the next block."""
    rows, stop, model = [], len(windows) if stop is None else stop, make()
    for a in range(start, stop, refit):
        model.fit(windows[:a], horizons)
        warm = max(0, a - 2)                  # let the state (not the fit) see the two windows before the block
        rows += run(model, windows[warm:min(a + refit, stop)], horizons, cap, score_from=a - warm, first=warm)
    return rows


LADDER: dict[str, Callable[[], Persistence]] = {
    "persistence": Persistence,
    "climatology": Climatology,
    "EWMA": EWMA,
    "Bayes (gamma-Poisson)": GammaPoisson,
    "Kalman (rate drifts)": Kalman,
    "Kalman (rate reverts)": lambda: Kalman(phi=None),
    "HMM (3 regimes)": HMM,
    "particle filter": Particles,
    "quantile regression": QuantileRegression,
    "quantile regression + conformal": lambda: Conformal(QuantileRegression()),
    "HMM + conformal": lambda: Conformal(HMM()),
}


def nile_windows(years: int = 10) -> list[Window]:
    """The Nile as a reservoir ledger: water since the start of each decade."""
    x = np.array(NILE, dtype=float).reshape(-1, years)
    return [Window(np.concatenate([[0.0], np.cumsum(row)])) for row in x]
