# Session watchdog

Keeps the polkit agent alive, because without it every password prompt hangs, and reports a dead desktop portal.

**Order:** 1
**Source:** `~/.important/scripts/session-watchdog.sh` and `session-watchdog.timer` (user unit), read on 2026-12-26.

| Field | Value |
|---|---|
| **Setpoint / metric** | An agent process exists; the portal answers a D-Bus ping within 8 s |
| **Sensor** | `pgrep` for known agents; `busctl … Peer Ping` for the portal |
| **Actuator** | Start the agent again as a user unit; for the portal only a notification |
| **Error** | Alive or not |
| **Gain** | One restart attempt per run |
| **Cadence** | 2 minutes after the previous run |
| **Stability check** | Repeated failures notify once, on the change of state |
| **Stop rule** | None; it does nothing outside a graphical session |

## Failure modes

- **The sensor sees the process, not the function.** An agent that lost its registration still looks alive.
- **No back-off.** An agent that starts and dies again is restarted every 2 minutes for ever, with a message each time.
- **Half a loop on purpose.** Restarting the portal would break open file dialogs, so a person decides.
