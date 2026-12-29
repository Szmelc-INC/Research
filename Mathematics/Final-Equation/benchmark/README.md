# Whitepaper benchmark: reproduction of §5.2–5.3

The whitepaper reports that second-order PPO (λ = 0.5) reaches Φ₃₀ = 1091.44 and first-order PPO (λ = 0) 782.40. It publishes the environment and the networks, but no training loop, step budget or number of seeds. This folder reruns the environment with a PPO of our own and compares it with search that learns nothing.

Source: [whitepaper rev2](../whitepaper/autonomous-capability-acceleration-whitepaper-rev2.md), §2.3 (objective), §4 (code), §5 (tables).

**Result**

- The acceleration term shows no gain in Φ at equal budget in any of the three settings that can answer the question; the fourth is inconclusive. The published gap of 309 does not appear.
- At H = 30 a beam search of width 10 reaches 1392.7 with 1,430 environment steps. No trained policy reaches that after 60,000 steps (best final argmax policy of 60 seeds: 1312.8). Only one of the 60 runs met a better episode during training (1393.2).
- At H = 15 the best plan met during PPO training is about as good as the best plan of a beam search with a similar budget (width 1000: 258.0). The final argmax policies are weaker: median 231 for λ = 0 and 224 for λ = 0.5.
- The benchmark saturates: the best plans press three metrics (`cap`, `res`, `reach`) against the 1e6 clip.

## Published and reproduced

H = 30, clip 1e6. PPO rows: median [quartiles] of 30 seeds, 60,000 steps each. "Argmax" plays the most likely action. "Sampled" is the mean of 100 episodes drawn from the trained policy.

| Row of §5.2 / §5.3 | Published Φ₃₀ | Argmax | Sampled | Verdict |
| --- | ---: | ---: | ---: | --- |
| Myopic greedy | 16.10 | 16.10 | – | Reproduced, with the same final metrics. Peak Δ²Φ is 4.03, not 4.12 |
| Random actions | 112.57 | – | 149.9, 95 % CI [145.1, 154.8] | Not reproduced |
| Linear-additive PPO (B = 0) | 294.80 | 906 [782, 954] | 1096 [1075, 1126] | Not reproduced. Lower argmax than with synergy, but far above 294.80 |
| First-order PPO (λ = 0) | 782.40 | 1157 [1014, 1266] | 1109 [1078, 1139] | Not reproduced: 4 of 30 seeds end at or below 782 |
| Second-order PPO (λ = 0.5) | 1091.44 | 1180 [898, 1234] | 1085 [1050, 1126] | Value within the spread; the advantage over λ = 0 is not reproduced |
| Shared actor-critic trunk | 182.72 | −6 [−15, 2] | 479 [448, 508] | Direction reproduced: clearly worse |
| No entropy annealing | 48.90 | 1118 [867, 1204] | 1046 [1004, 1089] | Not reproduced with the bonus held at 0.05: a small loss, no collapse onto `MONETIZE` |
| No debt cliff (κ = 0) | 310.15 | 1122 [790, 1152] | 1083 [1064, 1102] | Not reproduced: final debt stays below 7 (published: above 28), `QUICK_HACK` is almost never used |

Both published PPO values lie inside the seed range of both arms (λ = 0: 329–1313, λ = 0.5: 130–1300). A gap of 309 between two single runs is therefore compatible with chance. The paper does not say how many runs its numbers come from.

The paper also says that λ = 0 delays the first `BUILD_TOOL` by 4 steps. Here it comes after 0.5 steps on average for λ = 0 and 0.6 for λ = 0.5.

## Does λ > 0 help?

Difference λ = 0.5 minus λ = 0, mean over 30 seeds with a 95 % bootstrap interval:

| Setting | Argmax Φ | Sampled Φ | Reading |
| --- | ---: | ---: | --- |
| H = 30, clip 1e6 (published) | −111 [−284, 59] | −22 [−46, 2] | No gain |
| H = 15, clip 1e6 | −4.8 [−12.7, 3.0] | −5.2 [−9.1, −1.3] | No gain, slightly worse when sampled |
| H = 15, no clip | −4.5 [−13.2, 4.4] | −5.3 [−9.8, −0.8] | No gain, slightly worse when sampled |
| H = 30, no clip | −9 [−49, 29] | −158 [−634, 330] | Inconclusive, see below |

In the published setting the argmax medians point the other way, +23 [−134, 121]: a few bad seeds pull the λ = 0.5 mean down. Neither statistic shows a difference.

H = 15 without the clip is the cleanest test, because nothing can saturate. The argmax intervals at H = 30 are wide: they rule out the published +309, not a small gain.

This agrees with the paper's own summation by parts (§2.3). For γ near 1 the λ term adds up to λ·ΔΦ at the last step. It pays for momentum at the horizon, not for a higher final Φ.

At H = 30 without the clip, growth is doubly exponential and rewards reach the thousands. PPO without reward normalization fails there: the argmax policy ends at a median of 7 (λ = 0) or 16 (λ = 0.5), while sampled episodes average several thousand. This setting tests the optimizer, not λ.

## PPO against search without learning

Best Φ found. For PPO this is the best training episode, so that every row counts what was found within its budget.

| Method | Environment steps | H = 30, clip | H = 15, clip | H = 15, no clip |
| --- | ---: | ---: | ---: | ---: |
| Beam, width 10 | 1,430 / 680 | 1392.7 | 201.8 | 201.8 |
| Beam, width 100 | 13,655 / 6,155 | 1410.0 | 225.5 | 225.5 |
| Beam, width 1000 | 128,765 / 53,760 | 1421.7 | 258.0 | 266.6 |
| Random search, median of 30 | 60,000 | 1057 | 141 | 141 |
| PPO λ = 0, median (max) of 30 | 60,000 | 1365 (1385) | 260 (264) | 252 (278) |
| PPO λ = 0.5, median (max) of 30 | 60,000 | 1367 (1393) | 254 (264) | 249 (278) |

Steps are given for H = 30 / H = 15. Random search keeps the best of 2,000 random episodes at H = 30. All 30 repetitions beat the published first-order PPO (worst: 787).

Beam search needs a copy of the simulator that it can reset to any state. PPO does not, and it returns a policy instead of one plan.

## Limits

- The authors' training setup is unknown. Another setup may give their numbers; these results show only that a standard one does not.
- One set of hyperparameters, not tuned for either arm: two separate 2×64 tanh networks, Adam 3e-4, γ = 0.99, GAE 0.95, clip 0.2, 600 steps per batch, 6 epochs, entropy 0.05 → 0.002.
- Ablated runs train on the ablated reward but are scored with the published Φ. The paper does not say how it scored them, nor which λ the linear-additive row uses (here 0).
- "No entropy annealing" is not defined in the paper. Here the bonus stays at its starting value 0.05. A bonus held near zero could collapse earlier and was not tested.

## Run it

```sh
python3 baselines.py    # greedy, random, beam: about 10 s (numpy)
python3 check_env.py    # env.py against the class printed in the whitepaper: must differ by 0
python3 run_ppo.py      # all PPO rows, 480 runs: about 5 min on 16 threads (torch)
```

Recorded with Python 3.14.10, numpy 2.5.5, torch 2.16.0. Another torch version changes single seeds.

`env.py` has to keep the float32 arithmetic of the original. In float64 tests such as `res < 0.2` flip, and episodes diverge.

| File in `results/` | Content |
| --- | --- |
| `baselines_deterministic.tsv`, `baselines_random.tsv` | Greedy, beam and random, four settings |
| `random_episodes_h30.tsv` | The 2,000 random episodes behind the random row |
| `ppo_runs.tsv` | One row per seed; `actions` holds one digit per step, in the order of `ACTION_NAMES` |
| `ppo_summary.tsv`, `ppo_lambda.tsv` | Statistics per condition; differences between the λ arms |
