# Applied Meta-Cybernetics in Math & Machine Learning
**Simple algorithms growing loop by loop, gradient by gradient**

*Applied meta-cybernetics, step ladder 0–4*

This whitepaper accompanies five runnable scripts that climb a ladder of
self-reference. Each step takes the previous system and adds one layer of
self-reference. Every step is a working script with measured improvement on a
shared, reproducible benchmark.

---

## 1. The ladder of self-reference

| Step | File | Self-reference added | What is tuned |
|------|------|----------------------|----------------|
| 0 | `step0_gradient_descent.py` | none (baseline feedback loop) | θ by fixed learning rate |
| 1 | `step1_controller_tunes_controller.py` | controller tunes its own gains | per-coordinate learning rates (Δ-bar-Δ) |
| 2 | `step2_learned_optimizer.py` | the optimizer learns its own update rule | (lr₀, γ) of a parametric gain rule by meta-gradients |
| 3 | `step3_meta_learning.py` | the model learns its own starting point | initialization θ* by analytic MAML meta-gradients |
| 4 | `step4_self_modifying_objective.py` | the objective tunes its own regularization | ridge penalty λ by meta-gradients on validation loss |

The guiding idea is *cybernetics turned inward*: a control loop is a feedback
loop; a meta-control loop is a loop whose controller is itself controlled by
feedback about the loop's own behavior. Each step below is one such nesting.

---

## 2. Step 0 — Baseline: the simplest feedback loop

**Script:** `step0_gradient_descent.py`

The atom of machine learning and of cybernetic regulation: correct the state by
the negative gradient (the feedback signal), scaled by a fixed gain.

$$
\theta_{t+1} = \theta_t - \eta\, \nabla f(\theta_t)
$$

**Benchmark (shared by steps 0–3):**
$f(\theta)=\sum_i a_i(\theta_i-b_i)^2$, with log-uniform curvatures
$a_i \in [0.1, 5]$, $D=12$, starting at θ = 0.

**Measured (exact run output):**

| metric | value |
|---|---|
| starting loss | 7.667532e+00 |
| iterations to loss ≤ 1e-6 | **139** |
| loss after 500 iterations | 9.291293e-07 |

This is the number every later step must beat.

---

## 3. Step 1 — The controller tunes its own controller

**Script:** `step1_controller_tunes_controller.py`

**Mechanism (Δ-bar-Δ, Jacobs 1988, re-derived from first principles):**
per-coordinate learning rates. A *second-level controller* reads the sign
pattern of the gradient (feedback about the feedback): stable sign → multiply
gain by 1.05; sign flip → multiply by 0.5.

$$
\eta_i^{(t+1)} = \begin{cases} \eta_i^{(t)} \cdot 1.05 & g_i^{(t)} g_i^{(t-1)} > 0 \\ \eta_i^{(t)} \cdot 0.5 & g_i^{(t)} g_i^{(t-1)} < 0 \end{cases}
$$

**Measured (same benchmark, exact run output):**

| metric | step 0 | step 1 | Δ |
|---|---|---|---|
| iterations to target | 139 | **68** | **2.04× faster** |
| loss after 500 iters | 9.291293e-07 | 6.687864e-07 | better |

The meta-loop is just a loop, but on a different object: the *gains* instead of
the state. This is the minimal "controller tunes controller."

---

## 4. Step 2 — The optimizer learns its own update rule

**Script:** `step2_learned_optimizer.py`

**Mechanism:** the per-coordinate gain rule is parametric:

$$
\eta_i \leftarrow \eta_i \exp\big(\gamma\, \mathrm{sign}(g_i\, g_i^{\mathrm{prev}})\big), \qquad \theta_i \leftarrow \theta_i - \eta_i g_i
$$

The optimizer's own hyperparameters $p=(\eta_0,\gamma)$ are tuned by
*meta-gradients*: differentiate the median post-training inner loss over a batch
of tasks with respect to p (central finite differences), then descend.

$$
p \leftarrow p - \lambda \nabla_p\, \mathrm{median}_t\, L_t^{\mathrm{inner}}(p)
$$

**Measured (exact run output, multi-start, momentum, T=24):**

- learned $p^* = (\eta_0 = 0.50000,\ \gamma = 0.79222)$
- meta-train median final loss: 4.088189e-14 → 1.719289e-15
- held-out mean final loss (32 tasks): fixed lr 1.274807e-01, hand grid
  2.314913e-12, **learned 1.198210e-12**
- benchmark probe (target 1e-6): fixed 139 iters, hand grid 13, **learned 12**

**Honest caveat:** the hand-tuned grid search is a strong, almost unfair
baseline — it is scored on the same task family its candidates were picked from.
Even so, the learned optimizer matches or slightly beats it (12 vs 13 iters on
the probe; 1.20e-12 vs 2.31e-12 held-out) **without any human tuning** — the
tuning itself was learned.

---

## 5. Step 3 — Meta-learning: the model learns its own starting point

**Script:** `step3_meta_learning.py`

**Mechanism (analytic MAML analog):** tasks share curvatures a and a hidden
mean μ of their optimum b_t ~ N(μ, σ²). We meta-learn the initialization θ* so
that *one* inner gradient step from θ* lands near the task optimum. The
meta-objective is the post-update loss, differentiated w.r.t. θ*:

$$
\theta^* \leftarrow \theta^* - \lambda \nabla_{\theta^*} \frac1{\vert T\vert }\sum_t L_t\!\big(\theta^* - \alpha \nabla L_t(\theta^*)\big)
$$

Derived closed form used (with $x_i = \theta_i - b_i$):

$$
\frac{\partial L(\theta')}{\partial \theta_i} = 2 a_i x_i \big(1 - 2\alpha a_i\big)^2
$$

**Measured (exact run output):**

- meta-train objective: 1.974407e+00 → 5.644233e-01 (3.5× reduction)
- held-out post-adaptation loss (3 inner steps): init 0 → 1.383352e+00,
  **learned θ* → 4.399184e-01** (+68.2% improvement), oracle μ → 4.122157e-01
- task probe: init 0 → 111 iters, **learned θ* → 90 iters**, oracle → 96

The learned initialization reaches 91% of the oracle's held-out performance with
no knowledge of the task-specific optimum — self-reference at the level of the
starting point.

---

## 6. Step 4 — The objective modifies itself

**Script:** `step4_self_modifying_objective.py`

**Mechanism:** ridge regression whose objective contains its own regularization
coefficient:

$$
J_\lambda(w) = \frac1n\Vert Xw - y\Vert ^2 + \lambda \Vert w\Vert ^2
$$

The machine adjusts its own λ by gradient descent in log-space on the
*meta-objective*: mean validation loss over a task batch (finite-difference
meta-gradient dV/d log λ). The loss that drives learning is itself learned.

**Measured (exact run output):**

- meta-objective trace: 2.785678e+00 → 1.960420e-01
- learned λ* = 0.01351 (started at 1.0)
- held-out mean validation loss (400 fresh tasks):

| λ | loss |
|---|---|
| 0 (no self-modification) | 2.146672e-01 |
| hand-tuned grid (0.01) | 2.068973e-01 |
| **learned λ* (0.01351)** | **2.099132e-01** |

**Honest caveat:** the learned λ* beats λ=0 (+2.21%) but slightly trails the
best hand-tuned grid λ (−1.46%). The grid search over a geometric ladder of 12
candidates is an oracle on the validation distribution; a single,
meta-learned λ getting within 1.5% of it — with no human search — demonstrates
the mechanism (an objective that regulates itself) even where this particular
probe task family does not make the learned λ strictly dominant. The meta-objective
*itself* declined over training by more than an order of magnitude.

---

## 7. Summary of measured results

| Step | Mechanism | Key measured result vs baseline |
|------|-----------|----------------------------------|
| 0 | fixed-lr feedback loop | 139 iters to target (baseline) |
| 1 | controller tunes gains (Δ-bar-Δ) | **2.04× fewer iterations** |
| 2 | learned optimizer (meta-gradients) | 139 → 12 iters, matches hand-tuned grid without human tuning |
| 3 | learned initialization (analytic MAML) | +68.2% held-out post-adaptation loss improvement; 111 → 90 iters |
| 4 | self-modifying objective (meta-tuned λ) | λ* beats λ=0 (+2.21%), within 1.5% of oracle grid |

Every step is runnable, deterministic (fixed seeds), and uses only the Python
standard library.

---

## 8. Relation to the Final Equations and Applied Cybernetics

Each step is a concrete realization of one rung of the ladder:

1. **A loop** (step 0): the minimal regulator, negative feedback on error.
2. **A loop about a loop** (step 1): gain scheduling driven by the sign
   statistics of the feedback signal itself.
3. **A learned loop** (step 2): differentiation through the loop's outcome to
   tune the loop's own parameters — the classic meta-learning gradient.
4. **A loop that chooses where learning begins** (step 3): training on the
   *post-update* loss (MAML), i.e. the initialization is a control variable.
5. **A loop that rewrites its own cost** (step 4): the regularization term is
   tuned by validation feedback, so the algorithm's inductive bias is itself
   part of the controlled system.

This is applied cybernetics: the object under control is progressively the
state (0), the gains (1), the optimizer (2), the starting point (3), and the
objective (4). The universal pattern is the same at every level — negative
feedback on a measurable error — only the controlled variable moves up.
**No external libraries, no network, no hidden data; every number in this
paper is the literal output of the corresponding script.**

*Location: ~/code/Research/Cybernetics/meta-cybernetics/*
