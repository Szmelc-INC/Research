# Prompt Engineering

Sernik's prompting method distilled into principles, with an A/B test of the parts that can be measured. Task: SZTAB
T-0204, 2026-12-26.

Every claim below carries a label:
- **measured**: tested here, with the number and a 95% interval.
- **observed**: seen in real outputs, but not tested as an A/B.
- **declared**: stated in the sources, never tested.

Sources: the four reviewed rule files `SZMELC.md`, `AGENTS.md`, `RAPID.md` and `ATOMIC.md` (Sernik's "PromptMajster"
superset, 2026-12-26), `~/.claude/CLAUDE.md` and `~/.claude/RAPID.md`, and the ATOMIC skills table. The ATOMIC digest
names prompt engineering as his most used skill: 1,118 conversations, PromptMajster v1–v7. LLM-Bible and the WRAPI
chain templates were not read for this version. They are a follow-up, not a source of anything here.

## 1. The test

`eval/` holds a harness that uses only the standard library. It talks to Ollama on localhost and makes no network calls
beyond that.

- **Models:** `qwen3.5:4b` (96f38c742e0a), `gemma4:e4b` (dc35e8d9c606) and `llama3.2:3b` (a80c4f17acd5), each run with
  3 seeds.
- **Settings:** `temperature=0.7`, `top_p=0.9`, `num_ctx=8192`, `num_predict=1200` and `think=False`.
- **Size:** 3888 runs in total. Each run was checked to be unique, 20 were cut off at the token limit and 1 came back
  empty.
- **Experiments:**
  - E1 has 48 single-turn tasks: arithmetic in EN and PL, ordering, Python tracing, sorting, weekdays, globs and a log
    lookup. Each task runs under 5 system prompts.
  - E2 has 8 wording patterns with 12 tasks each. Each task comes in a "before" and an "after" prompt, and changes one
    thing only. Since 2026-12-29 `format_only` stands in for the invalid `positive` (§5); the other tasks are unchanged.
  - E3 (2026-12-29, T-0338) has 4 hard families with 12 tasks each, one prompt per task, to compare larger local models:
    `trace_hard` (a loop with branches and list writes), `state` (50 moves, swaps and pours over 7 boxes), `join`
    (filter 140 log rows on 4 conditions, then sum) and `records` (12 notes into a sorted JSON array). The model may
    show its working. Limits: `num_ctx=24576`, `num_predict=16000`.
- **Scoring:** `score` means the answer is right. `strict` means it is right and in exactly the requested form.
- **Intervals:** paired by task, from a bootstrap over tasks.
- **Full tables:** [results/report.md](results/report.md). Raw runs with outputs are in
  `results/runs-with-outputs.jsonl.gz`.

Reproduce:

```sh
cd eval
python3 -I make_tasks.py              # regenerates tasks.jsonl (fixed seed)
python3 -I ab.py selftest             # each grader passes the right answer and fails a wrong one
OUT=/tmp/pe.jsonl ./run-eval.sh       # resumable, about 2 h on one GPU
python3 -I ab.py report /tmp/pe.jsonl
```

`llama3.2:3b` scores 20–30% on E1 even with no system prompt, so its intervals are wide. Read the gemma and qwen rows.

## 2. Hypotheses, written down before the full run (2026-12-26)

Known at this point: only a smoke test of at most 27 runs per model, used to debug the graders. This section is kept
exactly as it was committed in `0ade2cb`. Results are in §3.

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

### Addendum before the E3 and `format_only` run (2026-12-29, T-0338)

Known at this point: pilots of 3–4 tasks per family on other seeds, used to fix the graders and pick the difficulty.
At the final size `qwen3.8:27b` got `state` 4/4, `join` 3/4 and `records` 4/4, and `trace_hard` 3/3;
`gemma-4-12b` got `state` 2/4, `records` 2/4 and `trace_hard` 1/3. After the pilots, the `records` prompt was changed to
name the allowed priorities, because one answer had failed on an unclear spec, and the token limit went up. A fifth
family, `clues` (ordering puzzles), was dropped: 100% in every pilot cell, so it could not separate anything.

1. `gemma-4-12b` scores below `qwen3.8:27b` over all E3 families (the interval excludes 0).
2. The three Qwen3.8-27B variants are not separated. That would mean "no difference found", not "equal".
3. `format_only`: no difference, with both arms near the ceiling (it was 100% strict for two small models in the pilot).

Limit known in advance: `qwen3.8:27b` is close to the ceiling, so E3 can show that a model is worse than it, but hardly
that one is better.

## 3. Results

### E1: standing system prompts (Δ score in points against no system prompt, [95% CI])

| arm | tokens in | gemma4:e4b | qwen3.5:4b | llama3.2:3b |
|---|--:|--:|--:|--:|
| `oneline` ("Be accurate and concise. Follow the requested output format exactly.") | 127 | −3.5 [−6.9, −0.7] | −4.9 [−9.7, −0.7] | −5.6 [−18.1, +6.9] |
| `atomic` (ATOMIC.md) | 905 | −2.8 [−7.6, +2.1] | −13.2 [−20.1, −6.9] | −5.6 [−17.4, +4.9] |
| `szmelc` (SZMELC.md) | 1853 | −2.1 [−6.9, +2.1] | **−27.8 [−36.1, −19.4]** | −1.4 [−13.2, +9.7] |
| `placebo` (unrelated text, same length) | 1575 | −0.7 [−2.8, +1.4] | −6.9 [−11.1, −2.8] | −11.1 [−24.3, +1.4] |

The baselines with no system prompt score 98.6 for gemma, 99.3 for qwen and 34.0 for llama.

Hypotheses against the result:
1. **Held, just.** `oneline` cost 3.5–4.9 points, inside the 5-point bound.
2. **Held, and worse than expected.** No standing prompt raised the score on any model.
3. **Answered for qwen only.**
   - On qwen, `placebo` costs 6.9 points and `szmelc` 27.8, so about 21 points come from what SZMELC.md says, not from its
     length.
   - On gemma, every arm is within noise.

**Mechanism (measured on qwen).** The brevity laws remove the visible working, and the arithmetic breaks.
- Under `szmelc`, qwen's wrong answers average 70 output tokens and its right ones 163. Under no system prompt its right
  answers average 323 tokens.
- The wrong answers are miscalculations, not broken format: 40 of 41 failures still end with an `ANSWER:` line.
- These token counts cover the arithmetic, ordering, glob and log tasks.
- The laws in question: "chat replies 1–4 short lines", "zero filler prose" and "rapid succession".

The same arithmetic task, `shop-00`, seed 1:

```text
no system prompt (298 tokens): … Net Change = 204 + 36 − 119 = 121 … ANSWER: 121          ✓
SZMELC.md       (36 tokens):  CALCULATION: (12 × 17) - (7 × 17) + 36 = 48. ANSWER: 48   ✗
```

**Scope.** The test was single-turn Q&A on 3–4B models with thinking off.
- It does not show that SZMELC.md hurts an agent in a harness, the job SZMELC.md was written for.
- It does show that an agent contract loaded as the system prompt of a plain question-answering call costs accuracy on
  small models.

### E2: one wording pattern at a time (pooled over models; per model in the report)

| pattern | Δ score | Δ strict | cost | verdict |
|---|--:|--:|---|---|
| `example`: one worked example | **+45.4** [+33.3, +56.5] | +45.4 | +47 tokens in | **held**, strongest effect (qwen +80.6) |
| `contract`: keys, types, "nothing else" | +0.9 | **+65.7** [+62.0, +69.4] | +15 tokens in | **held** exactly |
| `one_job`: one job per call | +13.9 [+9.7, +18.5] | +13.7 | 3× tokens in, 4 calls | **held** on all three models |
| `code_computes`: model lists, code sums | +13.9 [+6.5, +21.3] | +13.0 | −70% tokens out | **held** on gemma (+19.4) and llama (+30.6); qwen −8.3, not significant |
| `shouting`: calm against CAPITALS | +0.9 [+0.0, +2.8] | +0.9 | −22 tokens in | **inconclusive**: both arms at the ceiling |
| `verify`: "recompute a second way" | −6.5 [−15.7, +2.8] | −7.4 | 2× tokens out | **refuted**: no gain, double the output, 6 cut-offs against 1 |
| `question_last`: data first, question last | −5.6 [−10.2, −0.9] | −5.6 | +50% tokens out | **refuted** at about 1k tokens of data; says nothing about long context |
| `positive`: "Reply with the number alone" | +18.5 | 0.0 | – | **invalid test**, see §5 |

Real outputs, task 00, seed 1 (whitespace condensed):

```text
contract, gemma4:e4b
  before: ```json {"host": "auth-31.lan", "port": 58345, "protocol": "udp"} ```    score 1, strict 0 (fence, wrong key)
  after:  {"host": "auth-31.lan", "port": 58345, "proto": "udp"}                     score 1, strict 1

example, qwen3.5:4b
  before: 2024-01-28T15:02 disk=sdb full           wrong year, "state=" missing
  after:  2026-01-28T15:02 disk=sdb state=full     right
```

## 4. Principles

Each principle names its label and the strongest evidence behind it.

1. **Show one example of the output.** Measured: +45 points. If the output format matters, one input→output pair beats
   any amount of description.
2. **Write the output contract as a schema.** Measured: strict +66, at no cost to accuracy. Name every key and its type,
   and add "nothing else, no code fence". "Give me X as JSON" is not a contract.
3. **One job per call.** Measured: +14, at three times the input tokens. Worth it when accuracy matters more than
   tokens. Sernik's LAW 1 (microchunk) pays off here, applied to calls rather than file writes.
4. **The model extracts, code computes.** Measured: +14 on two of three models, with 70% fewer output tokens. This is
   ATOMIC's "hybrid math" rule, and it holds.
5. **Load a standing prompt only for the job it was written for.** Measured: −28 on qwen. An agent contract sent with a
   plain question costs accuracy, and most of that loss comes from its content, not its length. Keep the agent laws in
   the agent harness, and give plain calls one line or nothing.
6. **Never cap a reasoning answer's length.** Measured as a mechanism, with thinking off. "1–4 short lines" and "zero
   filler" cut the working, and the arithmetic breaks with it. Cap the format of the final line, not the length of the
   reply.
7. **Asking a model to check itself is not verification.** Measured: no gain, at double the output tokens. Verify with
   code, a test or a second independent call. LAW 5 ("every claim = run or read") agrees: the check has to be outside
   the model.
8. **Calm wording is enough.** Measured, but at the ceiling. Capitals and threats bought nothing here, and they cost
   tokens.
9. **Contracts before logic, then a tracer bullet, then deepen.** Declared in RAPID, CLAUDE.md and SZMELC. It is a
   workflow rule, which single-turn tests cannot reach.
10. **Persist live and keep work resumable.** Declared in LAW 2, LAW 3 and RESUMABILITY. This eval itself ran that way:
    it survived two Ollama HTTP 500 crashes and lost nothing.

## 5. What failed

- **The `positive` test measured the wrong thing.** Mental arithmetic with no working is beyond these models: strict is
  0 in both arms. The "after" arm scored higher only because the models disobeyed "number alone" and showed their
  working; gemma's output went from 4 to 94 tokens. "Positive beats negative wording" is still untested. A fair test
  needs a task the model can do with no working.
- **The `question_last` hypothesis was wrong** at this data size, on every model.
- **The `verify` hypothesis was wrong.** Self-checking cost tokens and bought nothing.
- **The rule files contradict each other** (observed). All quotes below are from the files, unedited:

  | rule | file | contradicting rule | file |
  |---|---|---|---|
  | "Never batch what can stream" | RAW ×4 | "Batch by Affinity: group micro-tasks that touch the same file … into a single atomic execution pass" | `~/.claude/RAPID.md` |
  | "Batch edits touching the same file/interface" | CLAUDE.md | "Never batch what can stream" | RAW ×4 |
  | "Use thin real boundaries (not fake mocks)" | RAW RAPID | "using thin stubs/mocks for secondary components" | `~/.claude/RAPID.md` |
  | "Chat replies 1–4 short lines" | SZMELC, ATOMIC | principle 6 above | measured |

- **Leftover harness text** (observed). RAW `AGENTS.md` and `RAPID.md` both end with "Reply only with the next action
  in a fenced code block, or @done when the task is finished and checked." That is a harness instruction glued into a
  rule file. Any model that loads the file as a system prompt will obey it.
- **The same laws repeat** (observed). The five laws appear almost word for word in all four RAW files. A harness that
  loads two of them spends the tokens twice; at 905–1853 tokens a file, the cost is not small.

## 6. Next

- ROADMAP topic 14, Polish or English prompts. E1 has a `shop`/`shop_pl` pair, which is a pointer, not a result: with
  no system prompt, gemma and qwen score 100 on both. A real test needs harder tasks in both languages.
- ROADMAP topic 18, which standing rules earn their tokens. Remove one block of SZMELC.md at a time and rerun E1 on qwen;
  the harness supports it, since each arm is a file in `eval/systems/`.
- A fair `positive` test, and `question_last` at 8k+ tokens.
- Done 2026-12-29 (T-0260): the skill built from this note, [prompt-engineering](../../Skills/prompt-engineering/SKILL.md).
