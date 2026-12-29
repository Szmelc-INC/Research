# RAPID: ordering work as a control problem

RAPID is Sernik's rule set for agents that work through a plan. It treats the plan as a graph and picks the next step by
feedback from the current state, not by its position in a list. This note condenses two private source files, both read on
2026-12-26: `~/.claude/RAPID.md` (the short engine, called A below) and the longer `RAPID.md` for Szmelc agents (B).

## The loop

| Element | In RAPID |
|---|---|
| Setpoint | A verified end-to-end result as early as possible |
| Sensor | Smoke check after every slice; files, tests and outputs read in this session |
| Comparator | Which tasks are unblocked now, and what each is worth |
| Controller | `priority = (U · V · I) / (C · R)`, each factor scored 1–5 |
| Actuator | Do the best task, then rescore |

U = unblock power, V = end-to-end value, I = interface stability, C = cost, R = rework risk. The division makes the
rule prefer cheap steps that are unlikely to be thrown away. Rescoring after each slice closes the loop; without it the
formula is only a better list.

Four rules shape the graph before the formula runs:

1. **Freeze contracts first**, so later parts plug in without changing their callers.
2. **Fire a tracer bullet**: a thin path from input to checked output, before any part is finished.
3. **Defer leaf work** such as polish, extra flags and early optimisation. B adds a limit: never defer security, data
   integrity or compatibility.
4. **Isolate failures**: keep verified results and repair the smallest failing piece.

## Where the two versions disagree

- **Batching.** A says "Batch by Affinity": group small edits to the same file into one pass. B says "Never batch what
  can stream": one small edit, one check. In loop terms this is the choice of a sampling rate. A saves overhead per step, B
  finds errors sooner. Neither file says when to use which; a sensible reading is to batch when a check is expensive
  and errors are cheap, and to stream otherwise.
- **Lookahead.** A demands a two-step lookahead before each choice. B has it in a heading but gives no procedure. The
  code here has no lookahead beyond U, which counts the direct dependants.

## What a measurement says

[`cybernetics.rapid`](../algorithms/cybernetics/rapid.py) implements the greedy rule. The benchmark draws 500 random
plans of 20 tasks and compares the *delay cost*, the sum of value × completion time, with that of the linear order.
Reproduce it with `PYTHONPATH=algorithms python3 -m cybernetics.rapid`.

<!-- table:rapid -->
| Rule | Delay cost against the linear order | Plans improved |
| --- | --- | --- |
| U·V·I / (C·R) | 0.861 | 96.4 % |
| U·V / C | 0.805 | 100 % |
| V / C | 0.824 | 98.8 % |
| random order | 1.005 | 50.6 % |
<!-- /table -->

RAPID clearly beats working down the list. On this cost the shorter U·V / C does better still, which is expected: the
model charges nothing for rework or for unstable interfaces, so I and R act as noise. The table therefore does not show that I and R
are useless. It shows that their value is unproven until rework is measured on real tasks. The factors here are also
independent and uniform, which real plans are not.
