# Forecasting a medium: a ladder from EWMA to a learned model

A loop that only reacts is always late. This note climbs from the simplest forecast to a learned one, one mechanism at a
time, scores each on real series, and lets the forecast drive an actuator.

- Code: [`forecast.py`](../algorithms/cybernetics/forecast.py) (the rungs),
  [`forecast_usage.py`](../algorithms/cybernetics/forecast_usage.py) (the experiments)
- Scores: [`results/forecast.json`](../algorithms/cybernetics/results/forecast.json)

## Setup

Every rung watches a running total and forecasts how much more will flow in the next h steps, as 19 quantiles.

- **5h usage:** the share of a 5-hour Claude allowance already used, in 5-minute bins, 9 days, 31 windows. Horizons 5 to
  120 minutes. The log is private, so only averages are published.
- **Nile:** annual flow at Aswan 1871–1970, as water per decade. Horizons 1, 2 and 5 years. Public domain, in the code.

**Score:** CRPS, which rewards forecasts that are both sharp and honest, divided by the CRPS of climatology (the average past)
at the same horizon. 1 = no better than the average past, lower is better.
**Protocol:** each block of 4 windows is forecast by models fitted on earlier windows only. The last 8 usage windows
were held out while the ladder was built.

## Results

Relative CRPS. "Active" = something flowed in the last 30 minutes and usage is below 0.89, where the planner decides.

<!-- table:forecast-scores -->
| Rung | Nile | Usage, development | Development, active | Usage, held out | Held out, active |
| --- | --- | --- | --- | --- | --- |
| Persistence: nothing more flows | 11.23 | 1.22 | 1.31 | 1.36 | 1.42 |
| Climatology | 1 | 1 | 1 | 1 | 1 |
| EWMA mean and variance | 0.75 | 0.97 | 0.84 | 0.77 | 0.64 |
| Bayes: gamma-Poisson with forgetting | 0.73 | 0.92 | 0.82 | 0.78 | 0.70 |
| Kalman, rate drifts | 0.77 | 1.04 | 0.92 | **0.75** | **0.62** |
| Kalman, rate reverts to its mean | 0.77 | 0.97 | 0.82 | 0.75 | 0.69 |
| Hidden Markov model, 3 regimes | **0.71** | 0.87 | **0.80** | 0.85 | 0.83 |
| Particle filter, log rate wanders | 0.78 | 0.90 | 0.82 | 0.91 | 0.89 |
| Quantile regression | 0.91 | 0.88 | 0.81 | 0.81 | 0.79 |
| Quantile regression + calibration loop | 0.93 | 0.88 | 0.83 | 0.78 | 0.74 |
| Hidden Markov model + calibration loop | 0.74 | **0.87** | 0.81 | 0.80 | 0.76 |
<!-- /table -->

Share of outcomes inside the 80 % interval, held-out usage, all origins:

<!-- table:forecast-cover -->
| Rung | 5 min | 15 min | 30 min | 60 min | 120 min |
| --- | --- | --- | --- | --- | --- |
| EWMA | 0.90 | 0.75 | 0.64 | 0.51 | 0.39 |
| Bayes | 0.95 | 0.88 | 0.89 | 0.84 | 0.77 |
| Kalman, rate drifts | 0.90 | 0.81 | 0.77 | 0.64 | 0.68 |
| Hidden Markov model | 0.85 | 0.86 | 0.85 | 0.88 | 0.76 |
| Quantile regression | 0.85 | 0.84 | 0.83 | 0.69 | 0.45 |
| Quantile regression + calibration loop | 0.89 | 0.88 | 0.86 | 0.79 | 0.63 |
<!-- /table -->

## What it says

1. **The winner changed on held-out data.** The hidden Markov model led on development data and fell behind EWMA, Bayes and
   Kalman on the last 8 windows, where the allowance burnt much faster. Its regimes have fixed, fitted
   rates, so it expects the old medium; the others follow the recent rate. On active origins all four lead it by 16–26 %, and the 90 %
   intervals exclude zero. Over all origins only the mean-reverting Kalman filter does so.
2. **More machinery did not pay.** The particle filter and quantile regression are not the best rung in any
   column, and on held-out data EWMA, Bayes and Kalman all beat both. Most differences between neighbouring rungs are too small for 13 and 8 windows to settle.
3. **EWMA has a good centre and dishonest intervals.** It treats the coming steps as independent, so its 80 % interval holds 39 %
   at two hours. Bayes and Kalman add the uncertainty about the rate itself, which grows like h² instead of h.
4. **The calibration loop repairs intervals, slowly.** At two hours it lifts quantile regression from 0.45 to 0.63, not to 0.80.
   Its evidence arrives h steps late, so its gain must fall like 1/h ([dead time](../equations/README.md#calibration-as-a-loop-with-dead-time)).
5. **Default choice: gamma-Poisson Bayes.** It has two numbers of state, stays within 0.09 of the best in every column and close
   to calibrated up to an hour. The closed loop below uses it.

## Closed loop: the forecast drives the pool

The [budget planner](../loops/budget-planner.md) caps the number of agents with a constant burn per agent. Here
[`budget.BurnForecast`](../algorithms/cybernetics/budget.py) learns that burn and allows the largest pool whose 95 % quantile stays
under the pause line (0.89). Simulated, with an ample weekly allowance so that only the cap decides, 33 windows (20 seeds for bursts).
Each cell: share of windows that crossed the line / mean use at the end of a window.

<!-- table:forecast-loop -->
| True burn | Constant | Learned mean | Learned 95 % quantile | Quantile + calibration loop |
| --- | --- | --- | --- | --- |
| As estimated | 0.00 / 0.84 | 0.00 / 0.84 | 0.00 / 0.84 | 0.00 / 0.84 |
| 3× the estimate | 1.00 / 1.00 | 0.36 / 0.85 | 0.09 / 0.79 | 0.03 / 0.73 |
| Drifts from 0.5× to 3× | 0.67 / 0.93 | 0.70 / 0.92 | 0.00 / 0.80 | 0.00 / 0.80 |
| Bursts, mean 1× | 0.60 / 0.92 | 0.63 / 0.93 | 0.49 / 0.90 | 0.18 / 0.77 |
| Bursts, mean 2× | 0.87 / 0.97 | 0.82 / 0.96 | 0.64 / 0.92 | 0.12 / 0.61 |
<!-- /table -->

- **Learning and the quantile fix different things.** Learning alone repairs a constant that is simply wrong (3×: from 1.00 to 0.36).
  Under drift and bursts a learned mean overshoots about as often as the constant; there the quantile is needed too.
- **A wrong noise model breaks the promise.** Bursts that hit all agents at once are outside the Poisson belief, so
  the "95 %" cap still fails in half of the windows. Counting its own misses fixes most of that, and costs use.
- **A cautious controller must keep probing.** The first version could scare itself into zero agents; an idle pool burns
  nothing, so it never learnt otherwise and stood still in 23 % of the windows at 2× bursts. Now a fresh window always runs one agent.

## Limits

- Nine days, one user, and a policy that changed on the way. Usage is driven by the autopilot, which reacts to usage, so
  these are forecasts of a closed loop and not of a free medium.
- The sensor changed: whole percents that lag, then tenths of a percent from 27 December.
- Five-minute origins inside a window are not independent; the intervals in the JSON resample whole windows.
- The held-out windows were scored twice. After the first time a test on synthetic data exposed a bug in the calibration loop
  (offsets were corrected for each other's quantiles after sorting). Beyond rounding, only the two calibration rows changed.
- The particle filter's grid got one calmer setting after a poor first score on the Nile.
- The comparison with the hidden Markov model was added after seeing the held-out scores.
- The calibration loop of the cap was added after the plain quantile had failed on bursts; the table uses fresh seeds.
- The closed loop is a simulation; the running autopilot still uses the constant.

## Run it

```sh
PYTHONPATH=algorithms python3 -m cybernetics.forecast_usage                       # Nile and closed loop
PYTHONPATH=algorithms python3 -m cybernetics.forecast_usage --logs DIR            # plus your own claude-budget log
PYTHONPATH=algorithms python3 -m cybernetics.forecast_usage --logs DIR --held-out # the last 8 windows
```

## Sources

- Kalman 1960 and the local-level model of the Nile: Durbin & Koopman, *Time Series Analysis by State Space Methods*. The fit here
  gives variances 15 176 and 1 456; they publish 15 099 and 1 469.
- Adaptive conformal inference: Gibbs & Candès 2021, [arXiv:2106.00170](https://arxiv.org/abs/2106.00170).
- Nile series: Cobb 1978, *Biometrika* 65:243–251.
