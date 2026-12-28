"""The forecasting ladder: each rung is checked against a world whose answer is known, then on the Nile."""
import json
import math

import numpy as np
import pytest
from cybernetics import budget, forecast, forecast_usage
from cybernetics.forecast import TAUS, Window


def poisson_windows(rng, n=30, size=60, rates=(0.5, 6.0), stay=0.95, unit=0.01):
    """A medium that switches between a calm and a busy regime."""
    out, s = [], 0
    for _ in range(n):
        x = np.empty(size)
        for t in range(size):
            s = s if rng.random() < stay else 1 - s
            x[t] = unit * rng.poisson(rates[s])
        out.append(Window(np.concatenate([[0.0], np.cumsum(x)])))
    return out


def test_crps_prefers_the_true_distribution():
    rng = np.random.default_rng(0)
    y = rng.standard_normal(4000)
    score = {k: np.mean([forecast.crps(m + s * forecast.Z, v) for v in y])
             for k, (m, s) in {"true": (0, 1), "shifted": (0.5, 1), "narrow": (0, 0.4), "wide": (0, 2.5)}.items()}
    assert min(score, key=score.get) == "true"
    assert forecast.crps(np.full(19, 2.0), 5.0) == pytest.approx(3.0)


def test_negative_binomial_is_the_gamma_poisson_predictive():
    rng = np.random.default_rng(1)
    draws = rng.poisson(7 * rng.gamma(3.0, 1 / 2.0, 200_000))
    q = forecast.negative_binomial_quantiles(3.0, 2.0, 7.0)
    for tau, n in zip(TAUS, q):
        assert np.mean(draws < n) - 0.004 <= tau <= np.mean(draws <= n) + 0.004


def test_kalman_finds_the_published_nile_variances():
    # Durbin & Koopman, Time Series Analysis by State Space Methods, section 2.10: 15099 and 1469.1
    model = forecast.Kalman(v=0.0)
    model.fit([Window(np.concatenate([[0.0], np.cumsum(np.array(forecast.NILE, dtype=float))]))], (1,))
    assert model.r == pytest.approx(15099, rel=0.03)
    assert model.q == pytest.approx(1469.1, rel=0.05)


def test_kalman_forecast_moments_match_simulation():
    model = forecast.Kalman(phi=None)
    model.fit(poisson_windows(np.random.default_rng(2), 3), (1, 4, 12))
    model.start(q=0.3, r=1.0, v=0.5, phi=0.8)
    for total, level in ((2.0, 2.0), (1.0, 3.0), (3.0, 6.0)):
        model.update(total, 1, level)
    rng, n = np.random.default_rng(3), 200_000
    cov = np.array([[model.pll, model.plr], [model.plr, model.prr]])
    level, rate = rng.multivariate_normal([model.level, model.rate], cov, n).T
    mean, var = model.moments()
    for h in range(1, 13):
        level = level + rate + rng.normal(0, 1, n)
        rate = model.mean0 + 0.8 * (rate - model.mean0) + rng.normal(0, math.sqrt(0.3), n)
        if h in model.horizons:
            j = model.horizons.index(h)
            seen = level + rng.normal(0, math.sqrt(0.5), n) - 6.0
            assert mean[j] == pytest.approx(seen.mean(), abs=0.05)
            assert var[j] == pytest.approx(seen.var(), rel=0.02)


def test_hmm_recovers_the_regimes_and_its_forecast_is_exact():
    model = forecast.HMM(states=2)
    model.fit(poisson_windows(np.random.default_rng(4)), (1, 6))
    ratio = model.rates.max() / model.rates.min()
    assert ratio == pytest.approx(12, rel=0.35) and np.diag(model.trans).min() > 0.9
    rng, n = np.random.default_rng(5), 100_000
    s = (rng.random(n) < model.belief[1]).astype(int)
    total = np.zeros(n)
    for _ in range(6):
        s = np.where(rng.random(n) < model.trans[s, 0], 0, 1)
        total += rng.poisson(model.rates[s])
    cdf = model.belief @ model.cdf[6]
    for k in (0, 3, 10, 20):
        assert cdf[k] == pytest.approx(np.mean(total <= k), abs=0.01)


def test_calibration_loop_repairs_an_overconfident_forecaster():
    class Overconfident(forecast.Climatology):
        def quantiles(self):
            return np.median(self.table, axis=1, keepdims=True) + 0.2 * (self.table - np.median(self.table, axis=1,
                                                                                                keepdims=True))

    windows = poisson_windows(np.random.default_rng(6), 60, rates=(20.0, 20.0))
    cover = {}
    for name, model in (("raw", Overconfident()), ("loop", forecast.Conformal(Overconfident()))):
        model.fit(windows[:10], (1, 4))
        rows = forecast.run(model, windows[10:], (1, 4), score_from=20)
        cover[name] = np.mean([r.in80 for r in rows])
    assert cover["raw"] < 0.4 and cover["loop"] == pytest.approx(0.8, abs=0.06)


def test_conformal_gain_stays_inside_the_dead_time_limit():
    from cybernetics.deadtime import discrete_spectral_radius
    for h in (1, 3, 6, 12, 24):
        assert discrete_spectral_radius(forecast.conformal_gain(h), h - 1) < 1


@pytest.mark.parametrize("name", list(forecast.LADDER))
def test_forecasts_use_only_the_past(name):
    windows = poisson_windows(np.random.default_rng(7), 8, size=30)
    changed = [*windows[:-1], Window(np.concatenate([windows[-1].level[:16], windows[-1].level[16:] + 5.0]))]
    got = []
    for data in (windows, changed):
        model = forecast.LADDER[name]()
        model.fit(data[:5], (1, 3))
        qs = []
        for total, k, level in forecast.flows(data)[-31:-15]:
            model.update(total, k, level)
            qs.append(model.quantiles())
        got.append(np.array(qs))
    assert np.array_equal(*got)
    assert (np.diff(got[0], axis=2) >= 0).all()


def test_watching_beats_the_average_past_on_the_nile_and_on_regimes():
    for windows, horizons, start in ((forecast.nile_windows(), (1, 2), 5),
                                     (poisson_windows(np.random.default_rng(8)), (1, 3), 20)):
        score = {n: np.mean([r.crps for r in forecast.evaluate(forecast.LADDER[n], windows, horizons, start)])
                 for n in ("climatology", "Bayes (gamma-Poisson)", "Kalman (rate reverts)", "HMM (3 regimes)")}
        assert all(v < 0.95 * score["climatology"] for n, v in score.items() if n != "climatology"), score


def test_log_reader_drops_stale_resets_and_keeps_gaps():
    t0 = 1_000_200_000                                              # invented samples
    old, new = t0 + 6000, t0 + 9000
    rows = [(t0 + 300 * i, old, i) for i in range(14) if i not in (5, 6)] + [(t0 + 4210, new, 1), (t0 + 4300, old, 50)]
    rows += [(t0 + 4200 + 300 * i, new, 1 + i) for i in range(1, 14)] + [(t0 + 6000, new, 3)]
    lines = [json.dumps({"ts": t, "h5_reset": r, "h5": u}) for t, r, u in rows] + ['{"ts": 1, "h5": null}']
    a, b = forecast_usage.read_windows(lines)
    assert np.isnan(a.level[5:7]).all() and np.nanmax(a.level) == pytest.approx(0.13)
    assert np.nanmax(b.level) == pytest.approx(0.14) and (np.diff(b.level) >= 0).all() and b.gap == 1


def test_learning_cap_holds_where_the_constant_fails():
    loop = forecast_usage.closed_loop(seeds=6)
    honest = loop["as estimated"]
    assert honest["quantile + calibration loop"]["used"] >= 0.95 * honest["constant"]["used"]
    for kind in ("3x the estimate", "drifts 0.5x to 3x", "bursts, mean 2x"):
        assert loop[kind]["quantile + calibration loop"]["over"] < 0.4 * loop[kind]["constant"]["over"]
        assert loop[kind]["quantile + calibration loop"]["used"] > 0.5      # not safe by standing still


def test_burn_forecast_learns_the_true_burn():
    cap = budget.BurnForecast(quantile=None)
    for _ in range(40):
        cap.observe(30, 30 * 0.0129)
    assert cap.burn(1) == pytest.approx(0.0129, rel=0.01)
    before = cap.burn(1)
    cap.observe(0, 0.0)
    assert cap.burn(1) == before


def test_a_scared_cap_still_probes_a_fresh_window():
    cap = budget.BurnForecast(gain=0.5)
    cap.margin = 10.0
    assert cap.agents(0.0, 15) == 1 and cap.agents(0.3, 15) == 0
    assert all(kind["quantile + calibration loop"]["idle"] == 0 for kind in forecast_usage.closed_loop(3).values())
