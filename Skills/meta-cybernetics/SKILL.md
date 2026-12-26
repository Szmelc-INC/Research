---
name: meta-cybernetics
description: Second-order control, the loop over the loop. Method for improving a loop that runs again and again (tuner, autoscaler, scheduler, agent loop, retry policy, training sweep, review or planning routine) from the logs of its own finished runs. Load it BEFORE editing the loop whenever a tuned loop has stopped working or keeps failing the same way, when its gains, cadence, thresholds, prompts or strategy should adapt to measured outcomes, when choosing between strategies from past results, when building self-tuning, self-improving or adaptive behaviour, or when someone wants a loop that supervises, tunes or rewrites another loop. Not for driving one metric to a target in a single run (feedback-loops) and not for adding mechanisms to a solution (incremental-complexity).
---

# Applied meta-cybernetics

A lower loop acts on the world. The upper loop acts on the **lower loop**: it reads the log of a finished run,
finds out what the loop got wrong about its world, and changes one thing in it before the next run.
One finished run of the lower loop, from its start to its stop rule, is an **episode**. It is the default unit
that the upper loop judges.

**Skip this skill** when the lower loop will not run again, when it writes no log (add the log first), or when a
quick sweep over its settings is cheaper than several episodes. If nothing drifts, tune once and freeze: in the
example below, the upper loop then gains nothing.

## 1. Gate: may you go up a level?

Check all five before you add or run an upper loop. One "no" means that the work is still on the lower level.

1. **Defined.** The lower loop has a metric, a guard, one knob, a cadence and a stop rule (`feedback-loops` has the card).
2. **Logged.** Every step has knob, metric, *predicted* effect, observed effect, guard and decision. At least 3 episodes.
3. **Safe alone.** It has its own fast guard and retreats *within* an episode, with the upper loop switched off.
   It need not be good, only bounded. An upper loop that judges finished runs is too slow to save one.
4. **Trusted sensor.** Repeated readings without a change agree within a known noise.
5. **Worth it.** The same fault shows in 2 or more episodes, or one effect ratio (section 2) is far outside the noise.

## 2. Observe the loop, not the world

Compute these from the log of each episode, with a script, not by eye:

| Loop metric | How | Tells you |
|---|---|---|
| **Effect ratio** | observed ÷ predicted change, fitted over all moves of the episode, each move matched to the reading that first shows it | Is the loop's model of its knob right? Healthy ≈ 1 |
| **Settling** | steps until the metric stays in the band | Speed |
| **Reversal rate** | sign changes of the error outside the noise ÷ steps | Too aggressive or too late |
| **Guard breaks** | count per episode | Safety |
| **Yield** | improvement ÷ cost (time, tokens, money) | Is the loop worth running? |
| **Saturation** | share of steps with the knob at a limit | Wrong knob or range |

The effect ratio is the most useful one, because it says *what* is wrong and by *how much*. The others only say that
something is. For a loop without a numeric knob, log a forecast before each action ("this fix removes 3 of 5
failures") and compare it with the outcome.

## 3. Change one thing per episode

Take the first row that matches. The rows run from cheap and reversible to deep.

| Pattern over the episodes | Meta-change |
|---|---|
| Moves and readings do not line up, or readings are stale | Fix the cadence or the sensor. Judge nothing else until that is done |
| Effect ratio r clearly not 1, similar within the episode | Correct the model: believed effect × r. Leave the gain alone |
| Ratio ≈ 1, many reversals | Lower the gain (×0.5) or wait longer |
| Ratio ≈ 1, no reversals, slow | Raise the gain (×1.2) |
| Ratio jumps around inside an episode | The effect depends on a condition: find it and keep one setting per condition |
| Knob saturated, or all settings tried and still failing | Change the strategy or the knob: the loop lacks the variety its world needs |
| Metric good, real outcome bad | The metric is wrong. **Stop and report**; its owner decides |

**Choosing between strategies:** log `context | strategy | forecast | outcome | cost` for every episode. Try each
strategy at least twice, then take the best mean *in this context*, and give an old loser another try only after a
drift. Two or three outcomes are a hint, not a ranking.

**Dead zone:** change nothing while the pattern is inside the noise. In a healthy system the usual meta-decision is
"hold".

## 4. Run the upper loop

1. **Baseline.** Replay or run at least 3 episodes with the lower loop frozen. Their mean cost and spread are what the
   upper loop has to beat, and their **worst episode** is the guard: a better mean with a worse worst case is a
   trade-off to report, not a win.
2. **After each episode:** compute the loop metrics → match a pattern → hold, or make one change *with a forecast*.
3. **Log every decision**, also "hold":

   `episode | loop metrics | pattern | meta-change (old → new) | forecast | result next episode | keep / undo`

4. **Judge the change** on the next episode by its forecast. Forecast missed or the guard broke: undo it. Changes to
   strategy or code need several episodes, because one good run may be luck.
5. **Automate it last.** Do the correction by hand first. Once the same correction worked twice, build it into the loop, with
   limits on the learned value, a cap on the change per episode, and a switch that freezes the upper loop.
   Then **test the brake**: let the world jump *against* what the loop has just learned (learned "weak knob", now
   the strongest effect ever logged) and check, in a replay or simulation, that the guard bounds that episode. Learning makes
   the loop sharper and therefore more fragile, and the first action after a jump is blind.
   **Price the brake** too: replay ordinary episodes with and without it. Take the loosest brake that keeps the bad case
   bounded. Jumps are rare and ordinary episodes are not, so a brake that slows every episode usually costs more
   than it saves.
6. **Stop** when the ratio is about 1 and the cost is back at its best for 3 episodes. Then only watch, and
   wake up on a pattern. Stop as well when the meta-budget (default: 10 % of the lower loop's cost) is used up.

**Never learn from a move whose effect is not visible yet.** Otherwise the upper loop learns "my knob does nothing" and turns
it harder. Once per episode is the safe default, because by then the moves have landed. Learning a *numeric* effect at every step
is fine, and slightly better in the example, but only if you know the delay and match each reading to the move behind it
and to the belief held at that time. Strategy, code and instructions change only between episodes. Emergencies belong to the
lower loop's fast guard.

## 5. What the upper loop must not touch

The target, the guard, the sensor, the log and its own keep rule are set from **outside**. A loop that can edit its own
yardstick will improve the yardstick. Propose such changes to the owner, with evidence. The same goes for the loop's
own permissions, budget and off switch.

## 6. One more level?

The upper loop is itself a loop, so the question returns: who tunes *its* gain? The default answer is **nobody**. Add
exactly one level, and only if

- the level below passes the gate in section 1, with its *meta-log* as the log, and has been stable for 3 episodes;
- its meta-log shows a repeated fault that a constant cannot fix;
- on the same episodes, the taller stack beats the shorter one, frozen, by more than the noise. If not, remove it.

Every level is slower than the one below and has far fewer observations. The highest level is a person with a goal.

## Required output

Put these in the final report itself, not only in a file: the gate (5 short answers), the meta-log with loop metrics and
the "hold" rows (merge long runs of them), frozen loop vs. final loop (mean **and** worst episode), the brake test,
and what still needs the owner's decision.

## Three domains

| | Ops / code | ML training | Agent workflow |
|---|---|---|---|
| Lower loop | Autoscaler, rate limiter, retry | One training run | Plan → act → check on one task |
| Episode | One load change until settled | One run or fixed step window | One finished task |
| Forecast | Utilisation after +n workers | Loss drop from this learning rate | "Two attempts, 20 minutes" |
| Typical fault | Capacity per worker changed | Best rate moves with data or batch size | Same wrong first approach each time |
| Meta-change | Update capacity per worker | New rate or schedule for the next run | One new rule in the instructions, tested on the next tasks |
| Off limits | Service target, alarms | Held-out test set | Acceptance tests, permissions, budget |

## Worked example (runnable)

[`examples/drifting-knob.md`](examples/drifting-knob.md): a loop whose knob changes strength. Retuning once per
episode halves the error. Retuning at every step does slightly better if each reading is matched to the right move, and is
a disaster if not. A third level adds nothing.

To hand the method to another agent, use [`prompt.md`](prompt.md).
