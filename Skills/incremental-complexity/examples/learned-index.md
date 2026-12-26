# Worked example: from a linear scan to a learned index

Find the position of a key among 50,000 skewed (lognormal) integers. A learned index replaces part of the
search with a model that predicts the position. Is that worth it here, and which part does the work? The code is
[`learned_index.py`](learned_index.py) (Python standard library only).

- **Metric:** probes per lookup: every key, table or model entry that is read. Not wall time, because in Python that
  would measure the interpreter. Fewer probes do not prove a faster index on real hardware.
- **Guard:** every answer is correct; half of the queries ask for absent keys.
- **Keep rule:** at least 5 % fewer probes and more than 2 standard errors, paired by query.
- **Cost:** words stored next to the keys.

## Ladder log

Output of `python3 -I learned_index.py`:

| step | one mechanism | why | probes | Δ vs best ± SE | words | wrong | decision |
|---|---|---|---|---|---|---|---|
| 0 | linear scan | dumbest thing that works | 38023.3 | | 0 | 0 | baseline |
| 1 | + sort | a scan reads everything; order lets us halve | 16.7 | -38006.7 ± 787.4 | 0 | 0 | keep |
| 2 | + leaf | predict the position with one line, then gallop | 29.9 | +13.3 ± 0.1 | 2 | 0 | revert |
| 3 | + root | one line misses the skew; route to a bucket first | 10.3 | -6.4 ± 0.1 | 4097 | 0 | keep |
| 4 | + leaf | retry: inside a bucket the keys are nearly linear | 9.2 | -1.1 ± 0.1 | 12289 | 0 | keep |
| 5 | + cache | remember recent answers | 10.2 | +1.0 ± 0.0 | 14337 | 0 | revert |

Final stack: sort + root + leaf

| ablation on dev | probes | Δ vs full |
|---|---|---|
| − root | 29.9 | +20.7 |
| − leaf | 10.3 | +1.1 |

Held-out queries, used once: binary search 16.7 → final 9.2 probes, 0 wrong

## What the log teaches

- **Step 2 is the tempting jump:** "replace the search with a model" directly. One line cannot follow skewed keys, the
  prediction is far off, and finding the way back costs more than the binary search it replaced.
- **Step 3 follows from that error.** A router splits the key range into 4096 buckets, and each lookup searches only one.
- **Step 4 retries the rejected idea** because the stack changed: inside one bucket the keys are close to a
  line. Router + lines together are a two-level learned index.
- **The gain of step 4 is small** (about 1 probe for 8192 more words). It passes the rule that was set in advance; with
  memory as a tight guard, the ladder would end at step 3. The ablation says the same: the router carries the result.
- **Step 5 fails because of the workload.** These queries hardly ever repeat, so a cache is one wasted probe. With a few hot keys
  it could win. A rejection belongs to its data and its stack.

`python3 -I learned_index.py --check` repeats the ladder on 5 other key sets and asserts the same decisions.
