# Worked example: from the mean to a meta-learner, and back

Every task is a sine wave with unknown amplitude and phase. The model sees 10 noisy points and predicts the
rest. The code is [`meta_learner.py`](meta_learner.py) (needs numpy).

- **Metric:** mean squared error on unseen points, 300 tasks. **Keep rule:** 5 % better and more than 2 standard errors,
  paired by task.
- **Same effort for everyone:** `mlp` and `reptile` are the same network with the same 100 gradient steps per task, and each
  takes the better of the same two learning rates. What `reptile` adds is the learned starting weights.

## Ladder log

Output of `python3 -I meta_learner.py`:

| step | one mechanism | why | MSE | Δ vs best ± SE | training | decision |
|---|---|---|---|---|---|---|
| 0 | mean | dumbest thing that works | 5.149 | | none | baseline |
| 1 | line | use x at all | 5.758 | +0.609 ± 0.121 | none | revert |
| 2 | mlp | the targets bend; a line cannot | 2.601 | -2.549 ± 0.195 | none | keep |
| 3 | wide | tempting: twice the width | 2.863 | +0.262 ± 0.139 | none | revert |
| 4 | reptile | 10 points are too few to learn 'sine' from scratch; learn the start from other tasks | 0.281 | -2.319 ± 0.171 | 34 s | keep |

Final: reptile. Held-out tasks, used once:

| variant | MSE |
|---|---|
| mean | 4.448 |
| mlp (= final − learned start) | 2.220 |
| final | 0.261 |
| rival: kernel smoother, no training | 0.230 |
| ceiling: told it is a sine | 0.002 |

Rival − final: -0.031 ± 0.033

## What the log teaches

- **Step 1 is worse than the baseline.** A line does not fit a curve that bends, and with ten points it overfits. "Linear before
  neural" is a good order to *try*, not a rung that is kept by default.
- **Step 3 is the reflex** "make it bigger". With 10 points and 100 steps, width is not what limits the network.
- **Step 4 follows from that diagnosis.** Other tasks have data, so learn the starting point from them (Reptile, Nichol et
  al. 2018). The error drops 8- to 9-fold with the same network and the same steps.
- **Then the cheap rival.** A kernel smoother without any training is just as good, within the noise. For *this* problem you
  would ship the smoother. Without the rival check the log would look like a clean win for meta-learning.
- **The ceiling shows what is really missing.** Told that the curve is a sine, plain least squares is about 100 times better
  than both. Knowledge about the problem beat every mechanism on the ladder.

Limits: the settings on offer came from earlier sweeps on the development tasks, and the smoother's sweep was wider (12
settings, against 4 for Reptile). The held-out tasks and the seeds of `--check` played no part in that, and the tie shows there
too. The smoother's amplitude scale and noise level suit these waves. Longer meta-training might well overtake it; that
would be the next step, with its cost in the log.

`python3 -I meta_learner.py --check` repeats everything for 4 other seeds and asserts the same decisions.
