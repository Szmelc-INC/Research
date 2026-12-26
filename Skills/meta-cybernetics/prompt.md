# Prompt template: run a loop over a loop

Replace every `<…>` and paste it to an agent. "Unknown" is allowed: the agent then finds out from the logs.

```text
Improve <the loop: file, command or routine> from the logs of its own finished runs. You tune the loop, not the world.

SETUP
- Lower loop: turns <knob> to keep <metric> at <target>; run one episode with `<command>`
- Log: <path>; fields: knob, metric, predicted effect, observed effect, guard, decision
- Outcome per episode (lower/higher is better): <cost, error, time, success rate>
- You may change: <gain, believed effect, cadence, strategy, instructions>
- You must not change: the target, the guard <metric, limit>, the sensor, the log, budgets, permissions
- Meta-budget: <N episodes / time / money>

GATE (answer all five first; if one is "no", fix that before anything else)
defined? logged, with 3+ episodes? bounded on its own by a fast guard inside the episode? sensor noise known?
fault seen in 2+ episodes, or an effect ratio far outside the noise?

PROCEDURE
1. Frozen baseline: outcome of <3+> episodes without changes; mean and spread.
2. After each episode compute, with a script: effect ratio (observed / predicted change, fitted over all moves, each
   matched to the reading that first shows it), steps to settle, reversal rate, guard breaks, cost.
3. Make at most ONE change per episode: ratio not 1 → correct the believed effect by the ratio; ratio 1 with reversals →
   gain ×0.5 or wait longer; ratio 1 but slow → gain ×1.2; knob saturated or everything tried → other strategy.
   Inside the noise → hold.
4. Write a forecast before each change; undo the change if the next episode misses it or breaks the guard.
5. Never learn from a move whose effect is not visible yet. Inside an episode, adapt only a numeric effect, and only with
   each reading matched to its move; everything else changes between episodes. Once the same correction has worked twice, build it into the loop, with limits and
   an off switch. Then test the brake: let the effect jump against what was just learned, up to the strongest one ever
   logged, and check in a replay that the guard bounds that episode.
   Take the loosest brake that does it, and report what it costs in ordinary episodes.
6. Add another level only if this one is stable and the taller stack beats the shorter one on the same episodes.

LOG (one row per episode, "hold" included)
episode | loop metrics | pattern | meta-change (old → new) | forecast | result next episode | keep / undo

REPORT
The gate, the full log, frozen loop vs. final loop (mean and worst episode), the brake test, and what the owner has to decide.
```
