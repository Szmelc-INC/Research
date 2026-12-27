# Nightly CI

Runs CI once a day, and only in repositories whose default branch moved, so that regressions surface without paying for idle runs.

**Order:** 1
**Source:** `~/.local/bin/gh-nightly-ci` and `gh-nightly-ci.timer` (user unit), read on 2026-12-26.

| Field | Value |
|---|---|
| **Setpoint / metric** | Every default-branch commit seen at 04:00 has had a CI run; guard metric: billed minutes |
| **Sensor** | Default-branch SHA from the GitHub API, compared with the last dispatched one |
| **Actuator** | `gh workflow run` for each workflow that carries the marker line `# gh-nightly-ci` |
| **Error** | SHA differs: yes or no |
| **Gain** | One dispatch per changed repository |
| **Cadence** | Daily at 04:00 |
| **Stability check** | It compares states, not events (level-triggered), so several pushes cost one run |
| **Stop rule** | None; errors are reported through `dc-notify` |

## Failure modes

- **A failed dispatch is forgotten.** The run stores `last_run = now` even when a repository failed. The next run
  skips repositories that were not pushed since then, so the failed one waits for its next push. The same happens to
  all other repositories after a `--repo` run.
- **Dead time of up to a day.** Fine as a safety net, too slow as a merge gate. That is why every PR is checked locally.
- **A missing marker is silent.** A workflow without a line that starts with `# gh-nightly-ci` is never started, and nothing
  reports it. `Szmelc-INC/Agentic-101` was in that state on 2026-12-26.
- **Green is not observed.** The script starts CI and does not read the result.
