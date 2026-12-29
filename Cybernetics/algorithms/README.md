# Algorithms

The Python package `cybernetics` (Python ≥ 3.10, numpy). Each module is one mechanism.

| Module | What it does |
|---|---|
| [`pid`](cybernetics/pid.py) | P, PI and PID with filtered derivative, anti-windup, saturation and load disturbance |
| [`deadtime`](cybernetics/deadtime.py) | Gain ceilings set by delay, continuous and discrete |
| [`loops`](cybernetics/loops.py) | Sensitivity, Bode's integral, contraction, scalar Kalman filter, requisite variety |
| [`homeostat`](cybernetics/homeostat.py) | Ashby's homeostat: blind second-order search for stability |
| [`learning_rate`](cybernetics/learning_rate.py) | Controllers around the gain of gradient descent |
| [`aimd`](cybernetics/aimd.py) | Fair sharing from one bit of feedback |
| [`collapse`](cybernetics/collapse.py) | Model collapse: a Gaussian refitted to its own samples, with real data mixed in |
| [`collapse_rare_ngram`](cybernetics/collapse_rare_ngram.py) | Model collapse, part 2: rare Zipf modes, a character trigram loop, and a controller of the real-data share |
| [`hierarchy`](cybernetics/hierarchy.py) | Exact stability and small-gain checks for loops that tune loops |
| [`final_equation`](cybernetics/final_equation.py) | The computable part of the Final Equation catalogue |
| [`budget`](cybernetics/budget.py) | Budget planner and guard of the autopilot, with a closed-loop simulation |
| [`regulator`](cybernetics/regulator.py) | Pace regulator of the autopilot: a worker cap that follows the measured burn |
| [`forecast`](cybernetics/forecast.py) | Watch a flow, forecast it with uncertainty: EWMA, Bayes, Kalman, HMM, particle filter, quantile regression, conformal loop |
| [`forecast_usage`](cybernetics/forecast_usage.py) | Scores that ladder on real series and in the budget loop |
| [`rapid`](cybernetics/rapid.py) | RAPID task ordering and its benchmark |
| [`equations`](cybernetics/equations.py) | Registry behind [`equations/README.md`](../equations/README.md) |

```python
from cybernetics.deadtime import discrete_gain_limit
discrete_gain_limit(2)   # 0.618: with two blind decisions, correct at most 62 % of the error per step
```

Install with `pip install -e .` in the repository root, or set `PYTHONPATH=algorithms`. Tests: `make test`.
