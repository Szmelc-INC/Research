# Model collapse, part 2: rare modes and a character trigram (T-0223)

Code: `algorithms/cybernetics/collapse_rare_ngram.py`, tests `algorithms/tests/test_collapse_rare_ngram.py`,
raw numbers `algorithms/cybernetics/results/collapse_rare_ngram.json`. Re-run: `python3 -I algorithms/cybernetics/collapse_rare_ngram.py`.

Each generation **replaces** the model (fresh fit). Synthetic data come from the previous model; real data are the
first `p` share of the true source.

## Rare modes (Zipf, K=100, s=1, n=1000 per generation, 20 generations, 20 seeds)
Survival is the share of the bottom-20% modes that occur in the last batch of 1000 samples. Its ceiling is not 1: even
a batch of purely real data misses some rare modes. The expected share is the mean of 1 − (1 − wᵢ)¹⁰⁰⁰ over those modes,
**0.881**.

| p    | survival (mean ± sd) | share of the ceiling |
|------|----------------------|----------------------|
| 0.00 | 0.155 ± 0.071        | 0.18                 |
| 0.05 | 0.455 ± 0.078        | 0.52                 |
| 0.10 | 0.580 ± 0.092        | 0.66                 |
| 0.20 | 0.728 ± 0.112        | 0.83                 |
| 0.50 | 0.835 ± 0.119        | 0.95                 |
| 1.00 | 0.880 ± 0.070        | 1.00                 |

Without real data a rare mode never returns once its count hits zero. With p > 0 it can: absence from one batch is then
not a permanent loss. About 20% real data keeps 83% of what is attainable.

The model's average probability mass on the rare modes would hide the loss. Resampling keeps that expectation constant for
every p: a few modes gain what the vanished ones lose.

## Character trigram (train 3500 chars per generation, 10 generations, held-out cross-entropy, 6 seeds)
| p    | ce gen 0 | ce gen 10 (bits/char) |
|------|----------|-----------------------|
| 0.00 | 3.923    | 5.857 ± 0.044         |
| 0.10 | 3.923    | 4.903 ± 0.023         |
| 0.50 | 3.923    | 4.187 ± 0.020         |
| 1.00 | 3.923    | 3.923 ± 0.000         |

Pure self-training degrades held-out text by ~1.9 bits/char in 10 generations. Real data slow the loss down but do not
stop it: at p = 0.5 it still rises by 0.26. Only p = 1 stays at the start value, and trivially so, because every generation
then refits the same text.

## Diversity controller (p0 = 0.05, 20 generations, 6 seeds)
The signal is the share of distinct bigrams in a synthetic sample of 3500 characters. It **rises** when the model
collapses, because the text turns into noise: from about 0.37 to 0.54 at p = 0. So a share above the target must raise p:
p ← clamp(p + 1.0 · (share − 0.45), 0, 1).

| Run                         | ce gen 20 (bits/char) |
|-----------------------------|-----------------------|
| p = 0                       | 5.862 ± 0.037         |
| controller, target 0.45     | 4.174 ± 0.011         |
| constant p = 0.5            | 4.184 ± 0.012         |

The controller settles at p ≈ 0.50 (mean of the second half) and prevents the collapse, but it does not beat a constant
p of the same size. What it adds is finding that p from a start of 0.05. The target was chosen with the healthy score
(0.37) and the collapsed one (0.54) already known, and it must lie between them. The real corpus itself scores 0.105, which
no generation of this model reaches, so that target would only drive p to 1.

**Correction (2026-12-29).** An earlier version had the opposite sign and a target of 0.30. It ended at 5.864, no better than
p = 0, and this note explained that with a signal "below the target". The signal was above it. With the wrong sign the
loop was positive feedback: worse text, higher share, less real data. It also scored samples whose length changed with p,
although the share depends on length.

## Caveat
A WrAPI draft of this loop kept one model and accumulated counts across generations (`train` never reset),
so its trigram numbers, including "controller beats p = 1", were an artifact. Discarded; only the rewritten loop above is cited.
