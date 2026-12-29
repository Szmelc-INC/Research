# Worked example: a loud prompt becomes a boring one

A program needs one record per expense note: date, payer, items, total. The prompt it uses never yields a usable
record. The code is [`expense_notes.py`](expense_notes.py) (Python standard library, models through a local Ollama).

- **Tasks:** 20 generated notes for development, 20 others used once at the end. All answers are known.
- **Scores:** `fields` = valid JSON with the agreed keys and every value right apart from the total. `usable` = that, and
  the total is right too.
- **Grader test:** `--check` passes right records and fails a wrong total, a wrong date, a code fence and plain text.

## Before

```text
You are a WORLD-CLASS accountant. BE EXTREMELY BRIEF!!! NEVER make a mistake!!!

Extract the expense note below as JSON with the date, who paid, the items and the total.

Double-check your work before you reply.
```

## After

```text
Extract the expense note below.
Return one JSON object and nothing else, no code fence. Keys:
- date (string, copied exactly as written in the note)
- paid_by (string)
- items (array of objects: name (string), qty (integer), price (integer, for one piece))

Example note: 7 Feb 25: 3 nails at 12 each; 2 brushes at 30 each. Paid by Iga.
Example reply: {"date": "7 Feb 25", "paid_by": "Iga", "items": [{"name": "nails", "qty": 3, "price": 12}, {"name": "brushes", "qty": 2, "price": 30}]}
```

Around it, code parses the date and computes `total = sum(qty * price)`.

## Log

`python3 -I expense_notes.py qwen3.5:4b`, 2026-12-29, temperature 0:

| version | fields | usable | Δ usable vs last kept [95% CI] | tokens in / out |
|---|--:|--:|--:|--:|
| 0 vague, loud | 0 % | 0 % |  | 122 / 191 |
| 1 + contract | 75 % | 0 % | +0 [+0, +0] | 180 / 88 |
| 2 + example | 90 % | 0 % | +0 [+0, +0] | 291 / 117 |
| 3 + code sums | 95 % | 95 % | +95 [+85, +100] | 269 / 109 |
| 4 + plain wording | 95 % | 95 % | +0 [+0, +0] | 239 / 109 |
| 5 + date rule | 95 % | 95 % | +0 [+0, +0] | 249 / 109 |
| 6 rule → code dates | 95 % | 95 % | +0 [-15, +15] | 238 / 107 |
| final − contract | 0 % | 0 % | -95 [-100, -85] | 189 / 168 |
| final − example | 95 % | 95 % | +0 [+0, +0] | 138 / 107 |

Held-out notes, used once:

| version | fields | usable | Δ usable vs last kept [95% CI] | tokens in / out |
|---|--:|--:|--:|--:|
| 0 vague, loud | 0 % | 0 % |  | 122 / 198 |
| 6 rule → code dates | 90 % | 90 % | +90 [+75, +100] | 238 / 108 |

## What the log teaches

- **The arithmetic was the real fault.** Replying with JSON only, the model got 0 of 20 totals right. Room for
  working might help and was not tested; one line of code makes the question moot.
- **`usable` alone hid two useful steps.** It stayed at 0 % while `fields` went from 0 to 75 to 90 %. A score stuck at
  the floor says nothing about a change, so look for a finer one.
- **The rule alone did not repair the one ambiguous date that was left.** The model read `2.08.2025` as 8 February with and
  without "day.month.year". Copying the date as written and parsing it in code repaired that note. The example in the
  prompt shows no dotted date; rule plus a dotted example is the cheaper fix to try first, and was not tested here.
- **Step 6 did not raise the score.** It repaired one note and broke another (`paid_by: "Filip here"`). It was kept because its
  target failure is gone and a parser is predictable, not because the number proves it.
- **Loud or plain made no difference** to the result. Plain is shorter by 30 tokens.
- **The parts overlap.** Without the contract every record was right except for the code fence, which breaks `json.loads`.
  Without the example nothing changed: the contract already carried the form here.
- **Both held-out failures** are "Filip here" again. The next change would be a rule for that key ("the name only"), tested
  on new notes, because these have now been seen.

Twenty easy, generated notes show large effects only. They say nothing about small ones.
