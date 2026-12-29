# Prompt template: write or repair a prompt

Replace every `<…>` and paste it to an agent. "Unknown" is allowed: the agent then finds out or asks.

```text
<Write | Repair> the prompt for this job: <what goes in, what must come out, who or what reads the output>.

SETUP
- Current prompt and the code that calls it: <path or "none">
- Model and settings: <model, temperature, thinking on/off, output limit>
- Real inputs: <path, 3–20 cases>; right answers: <path or "to be made">
- Known failures: <raw outputs, not descriptions>
- What matters: <accuracy | cost | latency>; target: <e.g. 95 % usable records>
- You must not change: <output consumer, model, budget, …>

PROCEDURE
1. Read the raw inputs and failures. Move sums, sorting, counting and lookups to code. The model finds the
   values in free text (no regex for that) or judges; code works on what it returns.
   Split jobs of different kinds into separate calls if accuracy matters more than tokens.
2. Write the output contract: every key, type, unit, format, what a text value must not carry, what to
   return when a value is missing, "nothing else". Add one worked example in the final form that is not a
   test case. State every rule the input leaves open.
   Do not limit the length of visible reasoning; fix only the form of the last line.
3. Delete roles, capitals, "be brief", "double-check yourself", duplicates, contradictions and leftover harness text.
4. Validate the output in code; retry once with the exact error, then fail loudly.
5. Test: fixed tasks, a code grader tested on one right and one wrong answer, one change per version, compared task by
   task. Read the failures before the next change. Both versions at 0 % or 100 % = the test shows nothing.
   At the end remove each part once, and run the held-out cases once.

REPORT
The prompt, the code around it, and this table (failed changes included):
change | failure it fixes | before → after | keep / undo
Say which claims you measured and which you did not.
```
