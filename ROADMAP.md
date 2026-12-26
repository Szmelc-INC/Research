# Research roadmap

Twenty research topics, best next step first. Scored on 2026-12-26 (SZTAB T-0205). Tasks marked in bold were created
from this board.

**Start here:** T-0222. The whitepaper reports a best result of Φ₃₀ = 1091 for the Final Equation controller, but its
training code is not in this repository. In a quick probe of the published environment, a beam search of width 10, with no
learning at all, reached 1393. Either the claim gets a real experiment or it gets corrected.

## Board

| # | Topic | Field | U V I / C R | Raw | Score | Task | Waits for |
|--:|---|---|---|--:|--:|---|---|
| 1 | Final Equation benchmark: does it hold? | equations | 1 5 4 / 2 2 | 5.00 | 8.00 | **T-0222** | – |
| 2 | Meta-cybernetics skill | cybernetics | 1 4 3 / 2 2 | 3.00 | 6.00 | T-0207 | – |
| 3 | Model collapse as a feedback loop | cybernetics | 1 4 3 / 2 2 | 3.00 | 6.00 | **T-0223** | – |
| 4 | Applied Cybernetics: citations | cybernetics | 2 4 2 / 3 2 | 2.67 | 5.33 | T-0142 | – |
| 5 | Stability of loops over loops | cybernetics | 1 5 4 / 3 3 | 2.22 | 4.44 | **T-0224** | – |
| 6 | Prompt engineering: the method | prompting | 1 5 4 / 3 2 | 3.33 | 4.33 | T-0204, done: [results](Machine-Learning/Prompt-Engineering/README.md) | – |
| 7 | Can the synergy matrix be learned? | equations | 1 3 3 / 2 2 | 2.25 | 3.60 | – | T-0222 |
| 8 | Final Equation: one canonical statement | equations | 1 5 4 / 3 3 | 2.22 | 3.56 | T-0201 | – |
| 9 | Applied Cybernetics v1 | cybernetics | 1 5 4 / 4 3 | 1.67 | 3.33 | T-0202 | T-0142 |
| 10 | Loops that regulate the autopilot | cybernetics | 1 5 4 / 4 4 | 1.25 | 2.50 | T-0210 | – |
| 11 | Can word statistics detect slop? | ML | 1 3 3 / 2 2 | 2.25 | 2.25 | – | – |
| 12 | Requisite variety of a test suite | cybernetics | 1 3 2 / 2 3 | 1.00 | 2.00 | – | – |
| 13 | Which ordering rule fits real work? | equations | 1 5 3 / 4 3 | 1.25 | 2.00 | – | T-0210 |
| 14 | Polish or English prompts | prompting | 1 3 2 / 2 2 | 1.50 | 1.95 | – | – |
| 15 | Meta-cybernetics in maths and ML | cybernetics | 1 5 3 / 5 4 | 0.75 | 1.50 | T-0203 | – |
| 16 | A homeostat for agents | cybernetics | 1 4 3 / 4 4 | 0.75 | 1.50 | – | T-0224 |
| 17 | What quantization costs | ML | 1 3 3 / 3 2 | 1.50 | 1.50 | – | – |
| 18 | Which standing rules earn their tokens? | prompting | 1 4 3 / 4 3 | 1.00 | 1.30 | – | – |
| 19 | Observe a medium, predict its future | cybernetics | 1 4 3 / 5 4 | 0.60 | 1.20 | T-0212 | – |
| 20 | KAN for symbolic regression | ML | 1 2 2 / 3 3 | 0.44 | 0.44 | – | – |

## Next steps

| # | Next concrete task | Lands in | Source |
|--:|---|---|---|
| 1 | Reproduce §5.2–5.3 of the whitepaper from its own code, or correct the table; PPO against plain search | Research | [whitepaper](Mathematics/Final-Equation/whitepaper/autonomous-capability-acceleration-whitepaper-rev2.md) §4–5 |
| 2 | `SKILL.md` + prompt, tested with one fresh `claude -p` run | Research | [Skills](Skills/) |
| 3 | Measure how much real data per generation keeps the variance and the rare modes | Cybernetics | paper §6.4 |
| 4 | Check each cited claim against the full text and fix the paper | Cybernetics | paper §10 |
| 5 | Level-by-level stability bound against the exact result; safe gain and timescale ratios for T-0210 | Cybernetics | paper §9, §4.2 |
| 6 | Done 2026-12-26: [principles, before/after examples, A/B test](Machine-Learning/Prompt-Engineering/README.md) | Research | T-0204 |
| 7 | Run the whitepaper's `OnlineSynergyCalibrator` on simulated runs with a known B; report the error per entry | Research | whitepaper §4 |
| 8 | `FINAL-EQUATION.md` with definitions, derivation, a computed example and the v5→v12 changelog; repair Eq. 28 and 95 | Research | [equations with status gap](https://github.com/sernik77/Cybernetics/blob/main/equations/README.md) |
| 9 | Finish v1: stochastic PoC 2, related work, result tables from real runs | Cybernetics | paper §10 |
| 10 | Design doc and metrics log for L0–L4, then one loop at a time | Agentic-101 | [ranker card](https://github.com/sernik77/Cybernetics/blob/main/loops/autopilot-ranker.md) |
| 11 | MATTR, MTLD, entropy and Yule's K on human against model text of equal length; AUC per metric | Research | [slop note](Machine-Learning/Notes/ai-slop-mitigation.md) §2 |
| 12 | Mutation-test the `cybernetics` package and compare the kill rate with assertion entropy | Cybernetics | paper §9 |
| 13 | Replay finished SZTAB tasks: RAPID, U·V/C and Δ²Φ against real cost and rework | Cybernetics | [RAPID note](https://github.com/sernik77/Cybernetics/blob/main/notes/rapid.md) |
| 14 | The T-0204 task set in both languages on 3 local models: pass rate and tokens | Research | [micro LLM note](Machine-Learning/Notes/micro-llm-extreme-quantization.md) |
| 15 | Gradient descent → tuned → self-tuning, one runnable step per layer, gain measured at each | Cybernetics | paper §6 |
| 16 | Local model on 20 small coding tasks: re-configure on failure against plain retry, by pass rate and tokens | Cybernetics | paper §9 |
| 17 | One small model at Q8, Q4 and Q2 on the R9700: perplexity, tok/s, VRAM | Research | [micro LLM note](Machine-Learning/Notes/micro-llm-extreme-quantization.md) §1.1 |
| 18 | Remove one block of `CLAUDE.md` or `SZMELC.md` at a time and rerun E1 of the T-0204 eval on qwen | Research | [incremental-complexity](Skills/incremental-complexity/SKILL.md) §4 |
| 19 | EWMA and a Bayesian update on the budget log, scored by calibration and error per horizon | Cybernetics | T-0212 |
| 20 | KAN, a small MLP and a polynomial fit on 5 equations from the catalogue: error and recovered form | Research | [algorithm design note](Machine-Learning/Notes/designing-ml-algorithms.md) |

"Paper" is [Applied Cybernetics](https://github.com/sernik77/Cybernetics/blob/main/theory/applied-cybernetics/applied-cybernetics.md).
Repositories: `sernik77/Research` (this one), `sernik77/Cybernetics`, `Szmelc-INC/Agentic-101`.

## How the score works

Score = U · V · I / (C · R) × field boost. What is scored is the next task, not the whole topic, so a big topic with a
cheap first step can rank high.

| Factor (1–5) | Meaning |
|---|---|
| U | 1 + the open tasks that wait for this one, at most 5 |
| V | Value of the result |
| I | How firmly it settles something that other work builds on |
| C | Cost in time and tokens |
| R | Risk that the work is thrown away |

| Field | Boost |
|---|--:|
| Applied cybernetics | 2.0 |
| Final equations | 1.6 |
| Prompt engineering | 1.3 |
| ML in general | 1.0 |

- **The order of the fields is Sernik's. The boost values are an assumption** made here; change them if the board feels wrong.
- For T-0142, T-0201–T-0204, T-0207, T-0210 and T-0212 the factors are the autopilot ranker's, from
  `agentic autopilot rank show --all` on 2026-12-26. The others were scored for this board. All of them are judgments.
- Equal scores are ordered by task number; topics without a task come last.
- Not scored: T-0190 (three network documents) and the import tasks T-0198 and T-0199. They are not research questions.
- The autopilot does not read this file. It puts every task tagged `top` ahead of the rest and orders those by its own raw
  score, without the field boost, so it may pick tasks in a different order.

## Keeping it current

When a task here is finished, remove its row, note what it changed for the others, and rescore. When fewer than three
unblocked rows have a task, create one for the highest unblocked row marked "–".
