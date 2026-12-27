"""
Step 3 — Meta-learning: the model learns its own starting point (MAML-style
learned initialization).

Concept: so far the self-reference lived in the optimizer's parameters. Here we
lift it one level: the *model's initial parameters* θ* become the object that is
tuned. We use a clean analytic MAML analog: each task is a quadratic
f_t(θ) = Σ a_i (θ_i − b_t,i)², tasks come from a family with a hidden shared
component (b_t ~ N(μ, σ²)), and the meta-objective is the loss *after one inner
gradient step* from θ*. Differentiating that post-update loss w.r.t. θ*
(the meta-gradient) tells us how to move the starting point so that a single
feedback loop (gradient step) lands closer to the task optimum. This is the
"learn how to learn" self-reference: the outer loop uses feedback about the
inner loop's outcome to tune where the inner loop begins.

Measured output:
  * post-adaptation held-out loss from init 0 vs learned θ* vs oracle μ
  * iterations to reach target loss on the task-family probe
"""

import math
import random


# ----------------------------------------------------------------------
# Task family: quadratics sharing curvatures a, task-specific centers b
# ----------------------------------------------------------------------

def make_shared(seed=7, D=8):
    """Shared problem structure: curvatures a and hidden center μ."""
    rng = random.Random(seed)
    a = [math.exp(rng.uniform(math.log(0.1), math.log(5.0)))
         for _ in range(D)]
    mu = [0.8 * (1.0 if i % 2 == 0 else -1.0) * rng.uniform(0.6, 1.2)
          for i in range(D)]
    return a, mu


def sample_task(rng, a, mu, sigma=0.4):
    b = [mu[i] + rng.gauss(0.0, sigma) for i in range(len(mu))]
    return a, b


def value(a, b, th):
    return sum(a[i] * (th[i] - b[i]) ** 2 for i in range(len(th)))


def grad(a, b, th):
    return [2.0 * a[i] * (th[i] - b[i]) for i in range(len(th))]


# ----------------------------------------------------------------------
# Meta-objective, one inner step (analytic full MAML)
# ----------------------------------------------------------------------

def meta_loss_from_theta(theta, a, b, alpha):
    """
    Loss after one inner gradient step from θ with rate alpha:
        θ'_i = θ_i − alpha·2a_i(θ_i−b_i)
        L(θ') = Σ a_i (θ'_i−b_i)²
    """
    s = 0.0
    for i in range(len(theta)):
        x = theta[i] - b[i]
        xp = x * (1.0 - 2.0 * alpha * a[i])
        s += a[i] * xp * xp
    return s


def meta_grad_from_theta(theta, a, b, alpha):
    """
    dL(θ')/dθ_i = 2 a_i x_i (1−2αa_i)²   where x_i = θ_i − b_i.
    """
    g = []
    for i in range(len(theta)):
        x = theta[i] - b[i]
        g.append(2.0 * a[i] * x * (1.0 - 2.0 * alpha * a[i]) ** 2)
    return g


def meta_gradient(theta, a, tasks, alpha):
    """Average meta-gradient over a batch of tasks."""
    D = len(theta)
    acc = [0.0] * D
    for _, b in tasks:
        g = meta_grad_from_theta(theta, a, b, alpha)
        for i in range(D):
            acc[i] += g[i]
    return [v / len(tasks) for v in acc]


def meta_objective(theta, a, tasks, alpha):
    return sum(meta_loss_from_theta(theta, a, b, alpha) for _, b in tasks) / len(tasks)


def meta_train(a, tasks, alpha=0.05, meta_lr=0.6, steps=50, D=8,
               seed=11):
    """
    Gradient descent on the meta-objective. Start θ* at 0 to demonstrate the
    learning of a good starting point.
    """
    theta = [0.0] * D
    rng = random.Random(seed)
    first = meta_objective(theta, a, tasks, alpha)
    last = first
    for _ in range(steps):
        batch = rng.sample(tasks, k=min(12, len(tasks)))
        g = meta_gradient(theta, a, batch, alpha)
        for i in range(D):
            theta[i] -= meta_lr * g[i]
    last = meta_objective(theta, a, tasks, alpha)
    return theta, first, last


def post_adaptation_loss(theta, a, tasks, alpha, inner_steps=3):
    """Run `inner_steps` inner gradient steps from θ; report final loss."""
    s = 0.0
    for _, b in tasks:
        th = list(theta)
        for _ in range(inner_steps):
            g = grad(a, b, th)
            for i in range(len(th)):
                th[i] -= alpha * g[i]
        s += value(a, b, th)
    return s / len(tasks)


def probe_iters(theta, a, b, lr=0.2, target=1e-6, max_iters=5000):
    """Iterations to target loss on a single task, starting from θ."""
    th = list(theta)
    for it in range(1, max_iters + 1):
        g = grad(a, b, th)
        for i in range(len(th)):
            th[i] -= lr * g[i]
        if value(a, b, th) <= target:
            return it
    return None


def main():
    D = 8
    a, mu = make_shared(D=D)
    alpha = 0.05

    # deterministic, disjoint streams
    train_rng = random.Random(21)
    test_rng = random.Random(22)

    train_tasks = [sample_task(train_rng, a, mu) for _ in range(60)]
    test_tasks = [sample_task(test_rng, a, mu) for _ in range(120)]

    # --- meta-learn the initialization -----------------------------------
    theta_star, first, last = meta_train(a, train_tasks, alpha=alpha)

    # --- evaluate post-adaptation behaviour ------------------------------
    zero_init = [0.0] * D
    l_zero = post_adaptation_loss(zero_init, a, test_tasks, alpha)
    l_learned = post_adaptation_loss(theta_star, a, test_tasks, alpha)
    l_oracle = post_adaptation_loss(list(mu), a, test_tasks, alpha)

    # --- same-task probe: iterations to target ---------------------------
    probe_b = [mu[i] + 0.3 for i in range(D)]
    p_zero = probe_iters(zero_init, a, probe_b)
    p_learned = probe_iters(theta_star, a, probe_b)
    p_oracle = probe_iters(list(mu), a, probe_b)

    # --- report ------------------------------------------------------------
    print("=" * 66)
    print("STEP 3  Meta-learning: learned initialization (analytic MAML)")
    print("=" * 66)
    print(f"D={D}, tasks: 60 train / 120 held-out; inner α={alpha} "
          f"(1-step meta-objective)")
    print(f"meta-train objective: {first:.6e} -> {last:.6e} "
          f"(reduction {first/max(last,1e-300):.1f}x)")
    print()
    print("-- held-out post-adaptation loss (3 inner steps, α=0.05) --")
    print(f"  init 0      : {l_zero:.6e}")
    print(f"  learned θ*  : {l_learned:.6e}")
    print(f"  oracle μ    : {l_oracle:.6e}")
    print(f"  improvement over init 0: "
          f"{(l_zero - l_learned)/l_zero*100.0:+.2f}%")
    print()
    print("-- task-family probe: iterations to loss ≤ 1e-6 --")
    print(f"  init 0      : {p_zero} iters")
    print(f"  learned θ*  : {p_learned} iters")
    print(f"  oracle μ    : {p_oracle} iters")

    print("-" * 66)
    print(f"THETA_STAR = {', '.join(f'{x:.4f}' for x in theta_star)}")
    print(f"MU = {', '.join(f'{x:.4f}' for x in mu)}")
    print(f"HELDOUT_loss0 = {l_zero:.6e}, loss_learned = {l_learned:.6e}, "
          f"loss_oracle = {l_oracle:.6e}")
    print(f"PROBE_zero = {p_zero}, PROBE_learned = {p_learned}, "
          f"PROBE_oracle = {p_oracle}")


if __name__ == "__main__":
    main()
