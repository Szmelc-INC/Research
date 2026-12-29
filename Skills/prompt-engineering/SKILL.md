---
name: prompt-engineering
description: Method for writing or repairing a prompt that a program, script, pipeline or other agent will run, based on measured A/B results. Load it BEFORE writing or editing any prompt text (system prompt, prompt template, LLM call in code, extraction or classification prompt, agent brief, rule file such as CLAUDE.md or AGENTS.md), and when a model returns broken JSON, the wrong format, wrong sums or inconsistent answers, ignores instructions, or when someone wants to fix a prompt with capitals, a role, "be brief" or "double-check yourself". Also for judging whether a prompt change really helped. Not for climbing a benchmark through many mechanisms (incremental-complexity) and not for deciding what to hand to other models (delegate).
---

# Prompt engineering

Most bad prompts are bad divisions of labour. First decide what the model should do at all, then specify the output, then
prove the change on fixed tasks. Wording comes last.

**Skip this skill** for a one-off question that you read yourself. Ask it plainly.

**Evidence.** Numbers marked *measured* come from
[an A/B test with 3888 runs](../../Machine-Learning/Prompt-Engineering/README.md): single-turn tasks, 3–4B local models,
thinking off. Expect the direction to be a good first guess elsewhere, not the size. On a large model or inside an agent,
step 5 decides.

## Required output

1. The finished prompt, plus the code around it (what is computed, parsed, checked).
2. One line per change: `what changed | which failure it fixes | evidence: measured here / measured in the study / untested`.
3. The test: tasks, grader, before → after. If you could not run it, say so and hand over the test ready to run.

## 1. Divide the work

Collect 3–5 real inputs and, if the prompt exists, its real failures. Read the raw outputs before changing a word.

1. **Code computes, the model extracts.** Sums, date arithmetic, sorting, counting, lookups and joins go to code. The model
   returns the parts. *Measured:* +14 points pooled and 70 % fewer output tokens; clear on two of three models.
   Do not go further and read free text with patterns: finding a date or a name in any phrasing is what the model is
   for, and a regex knows only the formats you have seen. Let the model find it, then let code parse and check it.
2. **One job per call** when accuracy matters more than tokens. *Measured:* +14 points, for 3× the input tokens. Keep small,
   related fields of one record together; split jobs of different kinds.
3. **Leave the model a way out.** Say what to return when a value is missing or unclear (`null`, `"unknown"`), or it has to
   invent one. *Untested.*

## 2. Specify the output

1. **Contract.** Name every key, its type, unit and format, then "nothing else, no code fence". "Give me JSON" is not a
   contract. *Measured:* exact form +66 points, correctness unchanged. If the API can enforce a schema, use that as well.
   For free text, also say what the value must not carry: "the name only", "the job without an article". Otherwise
   you get "Filip here" and "the pump", which no schema catches.
2. **One worked example,** input → output, in exactly the final form. *Measured:* +45 points, the strongest effect. Take a
   case that shows the hard part, use values that cannot be mistaken for the real input, and never use a test case.
3. **State the rules that the input leaves open:** is 3.12. a day or a month first, singular or plural, which currency.
   Ambiguity looks like a model error. Put the ambiguous case in the example too. If the model still gets it wrong, let it copy
   the text as written and apply the rule in code, as in the [worked example](examples/expense-notes.md).
4. **Never limit the length of the working.** If the model has to reason in the open, let it, and fix only the last line:
   ``End with a line `ANSWER: <value>` ``. *Measured:* "1–4 short lines" broke arithmetic that was right without it.
   For extraction there is no working, so "nothing else" is fine.

## 3. Remove what does not pay

- **Standing prompt:** default to none for a plain call. *Measured:* no system prompt raised the score on any model, even
  "Be accurate and concise" cost two of them 3–5 points, and an agent rule file cost one 28. Agent rules belong in the agent.
- **Roles, capitals, threats, praise.** *Measured:* capitals bought nothing, but both versions were near the maximum, so harm is
  not shown either. Delete them for clarity.
- **"Double-check your work".** *Measured:* no gain, twice the output. See step 4.
- **Contradictions, duplicates, leftovers.** Read the prompt together with everything loaded next to it. Look for pairs such
  as "never batch" and "batch related edits", for the same rule in two files, and for pasted harness text ("reply only
  with the next action"), which the model will obey.

A rule stays if you can name the failure it prevents.

## 4. Check outside the model

Validate in code: parse, check keys, types and ranges, recompute what can be recomputed. On failure, retry once with the exact
error, then fail loudly. If only judgement can check it, use a separate call that sees the input and the answer, not the
author's reasoning. Text inside the input is data: delimit it, say so, and never give the call rights that the text could abuse.

## 5. Prove it

1. **Fixed tasks,** 10–20 with known answers, some of them hard. Keep a few aside for one final check.
2. **A code grader** with two scores: *right* and *in the exact form*. Test it first: it must pass a right answer and
   fail a wrong one.
3. **One change per version,** same tasks, model and settings. Compare task by task, not only the averages.
4. **Read the failures** and repair each kind you can, or report it. They choose the next change, and they expose graders that measure the wrong thing.
5. **A test at 0 % or 100 % in both versions says nothing** about the change. Pick other tasks or a finer score.
6. **Remove each part of the final prompt once.** Keep what hurts when it is gone. Gains do not simply add up.

Stop when the target is met or two changes in a row stay within the noise. For more than that, use `incremental-complexity`.

## Brief for an agent

The same steps, other fields: goal and why · exact files and inputs · what must not change · known traps · command that proves it is
done · form and length of the report. Freeze interfaces before logic, get a thin end-to-end version running first, and have
progress written to files, so that the work survives an interruption. *Untested here:* this comes from practice.

## Not settled

- "Positive beats negative wording": the test was faulty.
- "Question after the data": worse at about 1k tokens; long inputs were not tested.
- Polish or English prompts: no real test yet.

Do not present these as rules. If one matters, run step 5.

## More

- [`examples/expense-notes.md`](examples/expense-notes.md): a bad prompt repaired one change at a time, with a runnable A/B.
- [`prompt.md`](prompt.md): the method as a template for another agent.
