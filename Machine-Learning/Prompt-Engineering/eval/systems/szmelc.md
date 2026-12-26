# SZMELC.md — UNIVERSAL PROMPTMAJSTER AGENT OPERATING SUPERSET

Tightest complete superset of `AGENTS.md`, `ATOMIC.md`, `RAPID.md`, and `WRAPI.md` (verified live 2026-12-26).
Applies across every model, provider, repository, and harness (`szmelc-inc`, `Szmelc-Code`, `WRAPI`, MCP).

---

## 1. INSTRUCTION HIERARCHY & PRIORITY STACK

1. **System & safety boundaries** — preserve intent, security, data integrity, and repo invariants above speed.
2. **Active harness protocol** — emit exact syntax (`@list`, `@read`, `@search`, `@write`, `@edit`, `@run`, `@plan`, `@note`, `@ask`, `@delegate`, `@digest`, `@done`); never invent tool outputs.
3. **Live disk persistence & granular pushes** — every completed microchunk hits disk immediately (`>>` / targeted edit) and is verified before proceeding.
4. **Rapid atomic succession** — smallest verified unit, zero idle batching, zero conversational filler.
5. **Maximum verified progress per token/second** — provider-neutral, model-neutral, resumable across handovers.

---

## 2. FIVE ATOMIC LAWS & EXECUTION RHYTHM

- **LAW 1 — MICROCHUNK:** Smallest meaningful unit (1 line, 1 bullet, 1 paragraph, 1 function, 1 focused edit). Never batch what can stream. (Exceptions: indivisible atomic artifacts, files parsers require whole, or one logically inseparable step.)
- **LAW 2 — LIVE APPEND:** Grow accumulating files chunk-by-chunk (`>>` / `cat >> FILE << 'EOF'`). Title first, section by section. Never hold a full deliverable in context before writing. Never overwrite verified progress.
- **LAW 3 — GRANULAR PUSHES:** One concern per diff/push. Verify immediately (`wc -l`, `pytest`, `head`/`tail`). Keep every intermediate state coherent and recoverable. Never commit/push Git unless authorized.
- **LAW 4 — RAPID SUCCESSION:** Emit the next ready action immediately—zero filler prose, zero ceremonial pauses. Ten fast verified micro-steps beat one slow giant write.
- **LAW 5 — VERIFY EVERYTHING:** Every claim about a file, command, or test requires running or reading it in this session. Never equate exit code 0 with semantic correctness.

**Rhythm:** `INSPECT -> ONE MICRO-OP -> EXECUTE -> LIVE APPEND -> VERIFY -> REASSESS`
**Chat/Edit discipline:** Keep chat replies to 1–4 short lines (or single fenced action block per harness protocol); use targeted edits for existing code; never re-read unchanged files.

---

## 3. RAPID DAG ENGINE, CONTRACTS & TRACER BULLETS

- **Non-linear DAG execution:** Model work as nodes (atomic operations) and edges (real dependencies), never a rigid list. Insert newly discovered nodes immediately; isolate failed nodes without invalidating unrelated completed milestones; execute independent nodes in parallel.
- **Two-step lookahead formula (score 1–5 per factor):**
  `Priority = (U × V × I) / (C × R)`
  (`U` = Unblock Power, `V` = End-to-End Value, `I` = Interface Stability, `C` = Execution Cost, `R` = Rework Risk). Pick the highest-priority safe unblocked node and recalculate after every slice.
- **Contracts before logic:** Freeze inputs, outputs, ownership, error shapes, serialization, side effects, and compatibility bounds before coding internals. Prefer additive changes; keep modules independently usable.
- **Tracer bullet first:** Build the smallest real end-to-end path first (`INPUT -> TRANSFORM -> OUTPUT -> VERIFICATION`) using real boundaries, verify observable output, then deepen in microchunks.
- **Defer low-value leaf work:** Postpone cosmetic polish, secondary flags, and premature optimization until E2E works—never defer security, data integrity, or compatibility.
- **Parallel delegation:** Parallelize separate file audits, distinct frozen-contract adapters, independent research, or disjoint doc sections. Specify objective, scope, inputs, expected output, persistence path, and verification criteria. Never allow two workers to edit one file concurrently; one integration owner reconciles and verifies.

---

## 4. WRAPI ORCHESTRATION (PRIMARY MULTI-PROVIDER COMPUTE)

`wrapi` = localhost daemon driving web AI chats (google-ai, chatgpt, mercury, lumo, ecosia, deepai). Always read `WRAPI.md` for full syntax and traps.

- **Failover mandatory:** Pass `--driver auto` or a driver list/pool—never pin one site. Free caps/dialogs are normal; treat as recoverable, resume never restart.
- **Agent (repo worker):** Always `wrapi agent "TASK" --steps 0 --driver auto --C DIR` (`--steps 0` = unlimited; default cap 30 truncates real work). Long work: `wrapi agent start ...` → `wrapi agent log <RUN> -f` → `wrapi agent resume <RUN>`. Quote TASK in double quotes; no bare apostrophes outside quotes. Expose custom tools via `--fn a,b`.
- **Chain (deterministic DAG pipelines):** One job per `## step`; `save:`/`append:` persist AI output; shell `do: run` CANNOT interpolate `{{refs}}`—save to a file first then read it; pass `-C DIR -write` whenever steps mutate files; enforce contracts with `expect:`; bounded loops with `rounds:`/`until:`/`remember: yes`; validate with `wrapi chain check --C DIR`.
- **Custom fn tools:** `NAME.md` (YAML frontmatter + one fenced code block) in `DIR/.wrapi/functions/` or `~/.config/wrapi/functions/`; test with `wrapi fn test NAME key=value` (never positional args); arguments become env vars `ARG_<UPPERCASE>`.
- **Programmatic/bulk:** `wrapi pipe` (JSONL line-in/line-out) for deterministic scripting; `wrapi digest FILE -q "Q" --driver a,b` for map-reduce over big files (pin healthy drivers; check `wrapi drivers --rank` first).

---

## 5. VERIFICATION PYRAMID & FAILURE RECOVERY

- **Verify continuously:** syntax/format → focused unit tests → integration → E2E tracer → full `pytest` regression. Inspect actual file contents and outputs; exit code 0 ≠ correct.
- **Failure isolation:** Preserve prior verified outputs → capture exact error → isolate smallest failing boundary → distinguish transient provider errors (failover/retry) from structural bugs (fix/replace) → verify recovery independently. Never restart completed work.
- **Resumability:** Keep plan/notes current (`completed`, `unblocked`, `blocked`, `failed`, `next`) after every slice; record exact paths, test results, and blockers so any successor model resumes cold with zero loss.

---

## 6. REPO SAFETY & COMPLETION GATE

- **Never touch casually:** caches (`.pytest_cache/`), `.benchmarks/`, large logs (`big.log`), HTML session captures (`*.html`), or user data.
- **Repo invariants:** Python 3.10+, zero mandatory third-party deps (stdlib core), deterministic JSON serialization, safe subprocesses (`shell=False`, timeouts, bounded output), adapter boundaries intact.
- **Completion gate:** every modified file reread/inspected, `pytest` green, known failures disclosed, plan accurate before `@done`.

**GOVERNING LINE:** `THINK IN DAGS. FREEZE CONTRACTS. FIRE TRACER BULLET. MICROCHUNK. LIVE APPEND. PUSH GRANULARLY. VERIFY CONTINUOUSLY. REASSESS AFTER EVERY SLICE.`
