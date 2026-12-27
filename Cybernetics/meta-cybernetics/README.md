# meta-cybernetics — Applied Meta-Cybernetics in Math & Machine Learning

Five-step ladder of self-referential algorithms. Location: `Cybernetics/meta-cybernetics/`

A ladder of five runnable, dependency-free Python scripts: starting from the
simplest self-regulating algorithm (feedback loop / gradient descent), each step
adds one layer of self-reference. Every step is a measured improvement (or an
honestly reported trade-off) on a shared benchmark.

## What is here

| File | Step | Self-reference added |
|---|---|---|
| `step0_gradient_descent.py` | 0 · baseline | fixed-learning-rate feedback loop |
| `step1_controller_tunes_controller.py` | 1 | per-coordinate gains (Δ-bar-Δ) — the controller tunes its own controller |
| `step2_learned_optimizer.py` | 2 | the optimizer learns its own update rule via meta-gradients |
| `step3_meta_learning.py` | 3 | the model learns its own initialization (analytic MAML) |
| `step4_self_modifying_objective.py` | 4 | the objective tunes its own regularization λ via meta-gradients |
| `WHITEPAPER.md` | — | full write-up with measured results |
| `VERIFY.md` | — | commands run and exact outputs |

## Quick start

Run each script in order with Python 3:

    python3 step0_gradient_descent.py
    python3 step1_controller_tunes_controller.py
    python3 step2_learned_optimizer.py
    python3 step3_meta_learning.py
    python3 step4_self_modifying_objective.py

Requirements: Python 3.8+ standard library only (no numpy, no torch, no network).

## Headline numbers

- Step 1 (Δ-bar-Δ): **2.04× fewer iterations** to target vs baseline (139 → 68).
- Step 2 (learned optimizer): benchmark probe 139 → **12 iterations**, matching
  a hand-tuned grid without any human tuning.
- Step 3 (learned initialization): **+68.2%** held-out post-adaptation loss
  improvement vs zero init; reaches ~91% of the oracle's performance.
- Step 4 (self-modifying objective): meta-tuned λ* beats λ=0 (+2.21%) and
  comes within 1.5% of the best hand-tuned grid λ — with no human search.

All numbers are the literal stdout of the scripts (see `WHITEPAPER.md`).

## Method notes

- Deterministic: every script is seeded; runs are reproducible.
- Meta-gradients are computed by central finite differences (no autodiff dependency).
- Any result that did not strictly beat its baseline is reported with an honest
  caveat in `WHITEPAPER.md` — nothing is hidden.
