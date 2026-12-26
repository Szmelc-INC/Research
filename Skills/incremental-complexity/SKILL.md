---
name: incremental-complexity
description: Method for growing a solution from the dumbest working baseline to an advanced one, one measured mechanism at a time, keeping only what earns its place (ablation). Load it BEFORE writing the first version whenever a task says to build, improve, speed up or beat something with a measurable result (model, features, classifier, heuristic, algorithm, index, cache, prompt, retrieval or agent pipeline), when someone wants to jump straight to a neural net, ensemble, framework or other fancy method, when several ideas could be combined and it is unclear which ones help, or when an existing stack has parts nobody can justify. Not for tuning one knob to a target value (feedback-loops) and not for fixes with a known answer.
---

# Incremental complexity

Start with the simplest thing that runs end to end, measure it, then add **exactly one mechanism per step**.
A step stays only if the number improves by more than the noise and is worth its cost. Otherwise it is
reverted. The result is a stack in which every part has evidence, and a log that shows what did not work.

**Skip this skill** when nothing can be measured (build the evaluator first), when the best design is already
known and cheap, or when the parts only work together (then the whole group is one mechanism; ablate it later).

## Required output: the ladder log

Measure row 0 **before you write any improvement**, add one row per step as you go, also the failures (in a
file if the work is longer than one sitting), and show the whole table in the final report:

`step | one mechanism | why this one | metric ± noise | Δ vs best | cost | keep / revert`

Above it, state four things in one line each: the metric and its command, the guard (what must not break), the
keep rule as a number, and the stop rule.

## 1. Freeze the measurement

1. **One metric, one command, fixed data.** Split off held-out data now and do not look at it until section 4.
2. **Add a guard:** correctness, tests, latency, memory. A step that breaks the guard is reverted, whatever it gains.
3. **Measure the noise.** Run the baseline with 3–5 seeds or repeats. Compare variants *paired* (same seeds, same
   inputs) and look at the difference per seed; that removes most of the noise.
4. **Set the keep rule before the first step.** Default: the mean paired gain is above 2 standard errors *and*
   above a minimum worth having (say 5 %, or whatever pays for the extra code).

If you change the evaluator later, the old rows are void: measure the current best again.

## 2. Build rung 0

The dumbest version that produces a valid answer end to end: predict the mean, scan the list, one prompt, one
rule. It takes minutes, tests the evaluator, and is often embarrassingly good. If you can, also measure two reference
points: a **ceiling** (oracle, noise floor, theoretical limit) and what is **in use today**. Baseline equal to
the ceiling means you are done.

## 3. Climb: one loop per mechanism

1. **Look at the errors**, not at a list of fashionable methods. Where is most of the loss or time now?
2. **Pick one mechanism** that attacks exactly that, the cheapest one first. Write down why it should help and
   roughly how much. If a much simpler thing could achieve the same, it goes first.
3. **Change only that.** Same data, seeds, budget and tuning effort as the current best. Two changes in one step
   means that you learn nothing about either.
4. **Measure, apply the keep rule, log the row.**
5. **Several cheap candidates at once** are fine if each one is a separate variant of the *same* current best. Keep
   only the winner, then measure the others again on top of it.
6. **Keep → commit** (one commit per step). **Revert → really remove the code**, including flags and helpers.
   Do not leave it "for later"; the log remembers it.

Rules that people break most often:

- **Within the noise = revert.** "Slightly better" and "should help in theory" are not evidence. If the step matters, buy
  more seeds, and decide the number before you look.
- **Tune both sides equally.** A tuned newcomer against an untuned baseline always wins. Same number of settings for each.
- **A bundle is not one mechanism.** "Linear model on all 8 inputs", "all pairwise products" or "a library with its defaults"
  bring in many parts at once. You may take the bundle as a step, but write "bundle" in the log and take it apart in section 4.
- **A rejection is valid only for that stack.** When something it depends on changes, a rejected idea may be
  tried again as a new step. Say what changed.
- **Many tries on the same data find luck.** Twenty useless ideas tested at 2 standard errors give a
  false "keep" in roughly 4 of 10 cases, more often with few seeds. Section 4 is there to catch it.

**Stop** when the first of these fires: target met; 3 rejections in a row; close to the ceiling; budget used up.
Then the next gain is probably in the data or the problem statement, not in one more mechanism.

## 4. Prove the final stack

1. **Leave-one-out ablation:** remove each kept mechanism in turn and measure, **and each part of a bundle** (every input,
   term, rule, prompt section). Drop everything whose removal does not hurt; later steps often make earlier ones
   redundant, and dead parts can cost accuracy. After a drop, repeat it for the rest.
2. **Cheap rival:** before you ship the most expensive rung, try the simplest known alternative to it with the same data.
   If they tie, ship the cheap one.
3. **Held-out check, once:** baseline and final stack on the data from section 1. A gain that shrinks a lot
   was partly luck; report the held-out number.
4. **Report** the full log, the ablation, the held-out result, and what you would try next.

## Typical ladders

Orders to consider, not recipes. Errors decide the next rung, and the best place to stop is usually in the middle.

| Problem | Rung 0 | → | → | → | Advanced |
|---|---|---|---|---|---|
| Lookup | Scan | Sort + binary search | Bucket router | Line per bucket | Learned index |
| Prediction | Mean / majority class | Linear model | One feature from the errors | Trees or small MLP | Pretrained or meta-learned |
| Speed | Straightforward code | Better algorithm | Batch / less I/O | Cache | Parallel, native |
| LLM pipeline | One plain prompt | Clear output format | Few examples | Retrieval | Tools, agent, several agents |
| Search / planning | Random or greedy | Local search | Better moves | Restarts / annealing | Learned heuristic |

## Worked examples (runnable)

- [`examples/learned-index.md`](examples/learned-index.md): sorting → learned index. The same linear model is
  rejected at step 2 and kept at step 4, after a bucket router has changed what it has to fit.
- [`examples/meta-learner.md`](examples/meta-learner.md): linear regression → MLP → meta-learner. Every step obeys the
  rules, the error falls 17-fold, and then a cheap rival without training does just as well.

To hand the method to another agent, use [`prompt.md`](prompt.md).
