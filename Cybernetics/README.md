# Cybernetics

[![Python ≥ 3.10](https://img.shields.io/badge/python-%E2%89%A5%203.10-blue)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](../LICENSE)

Feedback loops, self-regulation and loops that regulate loops: the theory, equations with code that computes them,
tested algorithms, and a catalogue of real loops.

| Folder | What is in it |
|---|---|
| [`theory/`](theory/README.md) | The Applied Cybernetics paper (draft) and a reading path |
| [`equations/`](equations/README.md) | Equations, each with code, a test and a worked number |
| [`algorithms/`](algorithms/README.md) | The Python package `cybernetics` and its tests |
| [`loops/`](loops/README.md) | Real loops, one card each: setpoint, sensor, gain, failure modes |
| [`notes/`](notes/README.md) | RAPID and imported research notes |

## What it has shown so far

- **A blind second loop helps, but not always.** Ashby's homeostat regains stability after about 72 % of
  environment changes (200 seeds). The same system without the second loop cannot, by construction.
  [Paper, §7.1](theory/applied-cybernetics/applied-cybernetics.md)
- **The budget planner cannot pace a week by counting agents.** In simulation with the default constants, steady work
  spends 90 % of the weekly allowance in 26 hours. The later pace regulator
  moves that to 75 hours, and a fixed target per window to 150. [Loop card](loops/pace-regulator.md)
- **Three Final Equation claims do not hold as stated:** the contraction bound (Eq. 28), λ_L = ln ρ(M_t) for changing
  matrices (Eq. 95), and the upper phase boundary, whose debt coupling is asserted but not given (Eq. 95). [Equations with status "gap"](equations/README.md)
- **The best forecaster on past data was not the best on new data.** A hidden Markov model led on development data; on 8
  held-out windows of a faster medium, EWMA, Bayes and Kalman filters led it. [Note](notes/forecasting.md)
- **RAPID beats a linear plan** by 14 % in delay cost on random plans, and a shorter formula beats RAPID on that
  measure. [Note](notes/rapid.md)

## Use

```sh
pip install -e '.[dev]'
make check     # merge gate: lint, tests, generated pages fresh, links and manifests valid
make build     # regenerate equations/README.md and the loop index
make poc       # rerun the experiments behind the paper (needs matplotlib)
```

To add an equation, write the function, a test that checks a property (not the formula again) and an entry in
[`equations.py`](algorithms/cybernetics/equations.py), then run `make build check`.

## Relation to `Research`

This folder was the `sernik77/Cybernetics` repository; it was merged back into `Research` with its full
history on 2026-12-27. The Final Equation catalogue ([`../Mathematics/Final-Equation/`](../Mathematics/Final-Equation/))
and the [`feedback-loops` skill](../Skills/feedback-loops/) live next to it in this repository.

## License

[MIT](../LICENSE)
