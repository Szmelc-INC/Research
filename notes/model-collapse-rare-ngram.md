# Model collapse, part 2: rare modes and a character trigram (T-0223)

Code: `algorithms/cybernetics/collapse_rare_ngram.py`, tests `algorithms/tests/test_collapse_rare_ngram.py`,
raw numbers `algorithms/cybernetics/results/collapse_rare_ngram.json`. Re-run: `python3 -I algorithms/cybernetics/collapse_rare_ngram.py`.

Each generation **replaces** the model (fresh fit). Synthetic data come from the previous model; real data are the
first `p` share of the true source.

## Rare modes (Zipf, K=100, s=1, n=1000 per generation, 20 generations, 20 seeds)
Share of the bottom-20% modes still present after 20 generations.

| p    | survival (mean ± sd) |
|------|----------------------|
| 0.00 | 0.155 ± 0.071        |
| 0.05 | 0.455 ± 0.078        |
| 0.10 | 0.580 ± 0.092        |
| 0.20 | 0.728 ± 0.112        |
| 0.50 | 0.835 ± 0.119        |
| 1.00 | 0.880 ± 0.070        |

Without real data a rare mode, once its count hits zero, never returns. About 20% real data keeps ~3/4 of them.

## Character trigram (train 3500 chars per generation, 10 generations, held-out cross-entropy, 6 seeds)
| p    | ce gen 0 | ce gen 10 (bits/char) |
|------|----------|-----------------------|
| 0.00 | 3.923    | 5.857 ± 0.044         |
| 0.10 | 3.923    | 4.903 ± 0.023         |
| 0.50 | 3.923    | 4.187 ± 0.020         |
| 1.00 | 3.923    | 3.923 ± 0.000         |

Pure self-training degrades held-out text by ~1.9 bits/char in 10 generations; real data hold it at the start value.

## Diversity controller (p0 = 0.05, target diversity 0.30)
ce after 20 generations 5.864 ± 0.035, same as p = 0. The controller drove p to 0 because the
trigram-diversity proxy of the synthetic text sits below the target. It did not prevent collapse: the
target and the signal were wrong. A usable controller needs a diversity signal that falls before the
tails are gone, judged against the rare-mode curve above.

## Caveat
A WrAPI draft of this loop kept one model and accumulated counts across generations (`train` never reset),
so its trigram numbers, including "controller beats p = 1", were an artifact. Discarded; only the rewritten loop above is cited.
