# SZTAB board

Lets one person steer many unattended workers: goals go in as tasks, open decisions come back as closed questions.

**Order:** 3 (sets the goals of the other loops)
**Source:** `sz help`; `unblockAnswered` and `Tick` in `internal/autopilot/engine.go`, `Szmelc-INC/Agentic-101` @ `5b41971`.

| Field | Value |
|---|---|
| **Setpoint / metric** | What Sernik wants, written as tasks with a priority; not a number |
| **Sensor** | Task logs and outcomes, notifications, answers to questions |
| **Actuator** | Add, reprioritise, tag, block or drop tasks; answer a question |
| **Error** | Judged by a person |
| **Gain** | Not measurable; one answer can release several tasks |
| **Cadence** | Hours to days for the person, one minute for the workers |
| **Stability check** | Every change is a git commit, so each decision can be traced and undone |
| **Stop rule** | A task ends as done, blocked or dropped |

## Failure modes

- **The slowest link is the person.** A blocked task waits for an answer. Closed questions keep that dead time short.
- **The queue feeds itself.** Workers and the curator may add tasks. If they add faster than they finish, the board
  grows without limit; nothing caps it today.
