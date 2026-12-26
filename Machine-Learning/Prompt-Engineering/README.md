# Prompt Engineering

Sernik's prompting method distilled into principles, with an A/B test of the parts that can be measured. **Work in progress.**

## Hypotheses, written down before the full run (2026-12-26)

Known at this point: only a smoke test of at most 27 runs per model, used to debug the graders.

E1, the standing (system) prompt on single-turn tasks, each arm against no system prompt:

1. `oneline` does not change the score by more than 5 points.
2. `atomic` and `szmelc` do not raise the score: their laws are about agents that write files, not about single answers.
3. If `szmelc` lowers the score, `placebo` (unrelated text of the same length) shows how much of that is length alone.

E2, one wording pattern at a time, "after" against "before":

| Pattern | Expected |
|---|---|
| `contract`: name the keys, the types and "nothing else" | strict up, score unchanged |
| `question_last`: long data first, question last | score up |
| `positive`: say what to do, not what to avoid | strict up |
| `verify`: ask for a second calculation | score up, more tokens |
| `one_job`: one job per call | score up, more input tokens |
| `code_computes`: the model extracts, code computes | score up a lot |
| `example`: one worked example | strict up |
| `shouting`: calm wording against capitals and threats | no difference |

Single-turn tasks cannot test live appends, granular pushes or DAG scheduling, so nothing here is evidence about those.
