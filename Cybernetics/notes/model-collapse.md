# Model collapse: how much real data holds the loop

First slice of T-0223. Code: [`collapse.py`](../algorithms/cybernetics/collapse.py), rerun with
`PYTHONPATH=algorithms python -m cybernetics.collapse`.

**Setting.** Each generation fits a Gaussian by maximum likelihood to n samples: k = pn fresh draws from the true
N(0, 1) and n − k draws from the previous fit. The fitted variance v is measured against the true variance.

**Derivation.** Let q = 1 − p, V = E[v], M = E[(fitted mean)²] and A = p + qV. The pooled second moment is
A + qM and the squared pooled mean is q²M + A/n, so

$$
V' = \left(1 - \tfrac1n\right) A + p q M, \qquad M' = q^2 M + \tfrac{A}{n} .
$$

Setting V′ = V and M′ = M, with 1 − q² = p(1 + q), gives

$$
\bar v = \frac{p (1 - \delta)}{p + q \delta}, \qquad \delta = \frac{1}{n (1 + q)} .
$$

For p = 0 this is 0, and the recursion is the known decay ((n − 1)/n)^t. For large n at fixed k it tends to
**k / (k + ½)**.

**Result.** The mean settles above zero for every k ≥ 1; there is no critical p for the mean variance. For k ≪ n the
level depends on the number of real samples per generation, not on their share: one real sample holds about 2/3 of the
variance whether n is 100 or a million. At larger p the shortfall grows from about 1/(2k) towards 1/k, the ordinary bias
of the maximum-likelihood variance.

| k | 1 | 2 | 5 | 10 | 50 |
|---|---|---|---|---|---|
| k / (k + ½) | 0.667 | 0.800 | 0.909 | 0.952 | 0.990 |

**Simulation.** 2000 chains, 8n generations, seed 20261226, true variance 1:

<!-- table:collapse -->
| n | real per generation | p | formula | simulated mean ± s.e. | median | 5–95 % of chains |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | 0 | 0.00 | 0.0002 | 0.0001 ± 0.0000 | 0.0000 | 0.000–0.000 |
| 10 | 1 | 0.10 | 0.6429 | 0.6441 ± 0.0163 | 0.4266 | 0.090–1.845 |
| 10 | 2 | 0.20 | 0.7727 | 0.7868 ± 0.0149 | 0.6103 | 0.168–1.970 |
| 10 | 5 | 0.50 | 0.8750 | 0.8864 ± 0.0110 | 0.7899 | 0.281–1.804 |
| 10 | 10 | 1.00 | 0.9000 | 0.9044 ± 0.0095 | 0.8340 | 0.354–1.709 |
| 30 | 0 | 0.00 | 0.0003 | 0.0001 ± 0.0000 | 0.0000 | 0.000–0.000 |
| 30 | 1 | 0.03 | 0.6591 | 0.6604 ± 0.0184 | 0.4476 | 0.142–1.811 |
| 30 | 2 | 0.07 | 0.7917 | 0.7972 ± 0.0159 | 0.6162 | 0.241–1.930 |
| 30 | 5 | 0.17 | 0.9000 | 0.9055 ± 0.0105 | 0.8037 | 0.383–1.766 |
| 30 | 10 | 0.33 | 0.9423 | 0.9466 ± 0.0077 | 0.8912 | 0.485–1.575 |
| 30 | 30 | 1.00 | 0.9667 | 0.9638 ± 0.0056 | 0.9377 | 0.591–1.411 |
| 100 | 0 | 0.00 | 0.0003 | 0.0001 ± 0.0001 | 0.0000 | 0.000–0.000 |
| 100 | 1 | 0.01 | 0.6644 | 0.6730 ± 0.0171 | 0.4599 | 0.172–1.710 |
| 100 | 2 | 0.02 | 0.7976 | 0.8110 ± 0.0152 | 0.6343 | 0.274–1.887 |
| 100 | 5 | 0.05 | 0.9065 | 0.9123 ± 0.0098 | 0.8100 | 0.425–1.731 |
| 100 | 10 | 0.10 | 0.9497 | 0.9505 ± 0.0070 | 0.8928 | 0.553–1.531 |
| 100 | 100 | 1.00 | 0.9900 | 0.9875 ± 0.0031 | 0.9809 | 0.766–1.229 |
<!-- /table -->

**Reading the table.** The mean flatters the loop. With one real sample the median chain keeps less than half of the
variance and the 5 % quantile less than a fifth, so judge a loop by its low quantiles, not by its average. Without
real data the late mean is carried by a few rare chains; its standard error is unreliable there, so the tests compare
p = 0 only up to generation n.

**Limits.** One Gaussian with two parameters, unbiased sampling, and real data that is fresh in every generation.
A Gaussian has no rare modes, so this model says nothing about the tails of a richer
distribution.

**Rare modes** are the subject of [part 2](model-collapse-rare-ngram.md): with 100 Zipf modes and 1000 samples per
generation, 20 % real data keeps about 83 % of the rare modes that a batch of purely real data shows, and none keeps
about 18 %. It also scores a character trigram model on held-out real text.
