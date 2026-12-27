# Autopilot ranker

Keeps the order of the task queue in line with what matters now, by rescoring it once per 5-hour window.

**Order:** 2 (changes what the workers pick next)
**Source:** `rankGate` in `internal/autopilot/engine.go`, `Rank` in `queue.go`, `Szmelc-INC/Agentic-101` @ `5b41971`; the rule is [RAPID](../notes/rapid.md), computed by [`rapid.priority`](../algorithms/cybernetics/rapid.py).

| Field | Value |
|---|---|
| **Setpoint / metric** | The next task is the one with the highest U·V·I / (C·R) |
| **Sensor** | One worker reads the queue and scores value, interface stability, cost and rework risk (1–5) |
| **Actuator** | `autopilot score ID V I C R`; U comes from the graph (1 + open tasks waiting for it, at most 5) |
| **Error** | None is computed: the order is recomputed from scratch |
| **Gain** | Not applicable, a new ranking replaces the old one |
| **Cadence** | Once per 5h window, before any worker starts; workers wait at most 30 min for it |
| **Stability check** | Resumed tasks come first, so a new ranking cannot thrash work that has started |
| **Stop rule** | Skipped once u₅ ≥ 0.88; a task that ran 4 times without finishing is blocked for a person |

Two things outrank the score: resumed tasks and "top" tags.

## Failure modes

- **Open loop.** Nobody compares the scores with what the tasks later cost or delivered, so a biased ranker stays
  biased. The missing sensor is the real run time and outcome per task.
- **The "top" tag beats every score.** On 2026-12-26, 12 of 52 queued tasks carried a tag of that kind. While any of
  them is ready, the score only orders tasks inside that group.
