# Nightly CI

Runs CI once a day, and only in repositories whose default branch moved, so that regressions surface without paying for idle runs.

**Order:** 1
**Source:** a CI dispatcher script and its user timer, read on 2026-12-26, fixed on 2026-12-29.

| Field | Value |
|---|---|
| **Setpoint / metric** | Every default-branch commit seen at 04:00 has had a CI run; guard metric: billed minutes |
| **Sensor** | Default-branch SHA from the GitHub API, compared with the last one handled without errors |
| **Actuator** | `gh workflow run` for each workflow that carries the marker line `# gh-nightly-ci` |
| **Error** | SHA differs: yes or no |
| **Gain** | One dispatch per changed repository |
| **Cadence** | Daily at 04:00 |
| **Stability check** | It compares states, not events (level-triggered), so several pushes cost one run |
| **Stop rule** | None; errors are reported through `dc-notify` |

## Failure modes

- **A failed dispatch was forgotten (fixed 2026-12-29).** The run stored `last_run = now` even when a repository failed, and
  the next run skipped everything not pushed since then. A `--repo` run had the same effect on all other repositories, and a
  failed read of the workflow list counted as "no workflows". Now only the SHA decides, and it is stored only after every
  dispatch of that repository succeeded. The time filter was an event-triggered shortcut in a level-triggered loop.
- **A permanent failure repeats.** A workflow that can never be dispatched is retried and reported every day until someone fixes it.
- **Dead time of up to a day.** Fine as a safety net, too slow as a merge gate. That is why every PR is checked locally.
- **A missing marker was silent (fixed 2026-12-29).** A workflow that only `workflow_dispatch` can start, without a line that starts
  with `# gh-nightly-ci`, is now reported when its repository moves; `--audit` lists all of them. The line
  `# gh-nightly-ci: off` marks one as manual on purpose.
- **Green is not observed.** The script starts CI and does not read the result.
