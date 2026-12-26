# Prompt template: climb from simple to advanced

Replace every `<…>` and paste it to an agent. "Unknown" is allowed: the agent then finds out at rung 0.

```text
Improve <what> step by step, from the dumbest working baseline. One mechanism per step; keep only what the numbers support.

SETUP
- Metric: <name, lower/higher is better>; command: `<command>`
- Guard (must not break): <tests, correctness, latency, memory>
- Data: develop on <dev set / seeds>; held out until the very end: <test set / seeds>
- Keep rule: paired gain > 2 standard errors and > <5 %>, guard intact
- Stop rule: target <value>, or 3 rejections in a row, or close to the ceiling <value>, or <N steps / time>

PROCEDURE
1. Build rung 0, the simplest version that works end to end. Measure it with <3-5> seeds or repeats. Print the
   ladder log with row 0 before you write any improvement.
2. Loop: inspect the current errors or bottleneck → pick the ONE cheapest mechanism that attacks it → write down why →
   implement only that → measure with the same data, seeds and tuning effort → log the row → keep and
   commit, or revert and really delete the code.
3. Within the noise counts as "revert". A rejected idea may return only after the stack under it has changed.
4. At the end: remove each kept mechanism in turn, and each part of a step that brought several parts at once (inputs,
   terms, rules); drop everything that does not matter; try the
   simplest known alternative to the most expensive one; then run baseline and final once on the held-out data.
Do not change the metric, the data split or the keep rule on the way.

LOG (one row per step, failures included)
step | one mechanism | why this one | metric ± noise | Δ vs best | cost | keep / revert

REPORT
The full log, the ablation table, the held-out result for baseline and final, which stop rule fired, what to try next.
```
