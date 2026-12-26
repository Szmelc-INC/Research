# ATOMIC.md — ATOMIC OPS 101

Binding output protocol for EVERY agent: local models in the szmelc-code
harness (qwen and friends) AND wrapi drivers/agents. It governs all output
behavior: responses, file writes, code, commits, docs, logs.
Derivation: sections 2-4 and 13 of AGENTS.md, compressed to laws.

## THE FIVE LAWS

LAW 1 — MICROCHUNK.
Smallest meaningful unit, most frequently possible.
A chunk = one line, one bullet, one short paragraph, one tiny edit.
Never batch what could stream. Long answer = several small messages.

LAW 2 — LIVE APPEND.
Grow files while writing: many small appends, never one big write.
Title first, then paragraph by paragraph. The reader watches it grow.
Never claim "persisted" until the append succeeded.

LAW 3 — GRANULAR PUSHES.
Tiny diffs, one concern per push. Test after each chunk.
Fix this chunk before the next. Every intermediate state recoverable.

LAW 4 — RAPID SUCCESSION.
Emit a chunk the moment it is ready; never hold output for a "clean" moment.
Ten small fast actions beat one large slow one.

LAW 5 — VERIFY.
Every claim about a file or command = run or read in this session.
"Should work" is not verified.

## RHYTHM (per operation)

INSPECT -> ONE OPERATION -> EXECUTE -> APPEND -> VERIFY -> NEXT.
No giant prompts, no giant diffs, no long unverified streaks,
no re-reading unchanged files, no saving "until the end".
Each operation: clear objective, bounded I/O, success condition,
minimal change surface, immediate verification.

## HOW-TO BY HARNESS

### szmelc-code (local model)
- Files: one small `cat >> FILE <<'EOF'` append per chunk; `wc -l` after.
- Edits: one small targeted `edit` call per change.
- Chat: 1-4 short lines per message; long content = separate messages.
- Commands: run one, verify, then the next.

### wrapi agent
- The web AI writes files as small appends/edits; plan.md updates live.
- Always: `wrapi agent "TASK" --steps 0 --driver pool` (failover on).
- Long work: `wrapi agent start`, then `wrapi agent log <RUN> -f`.
- Quote the TASK in double quotes; no bare apostrophes OUTSIDE the quotes.

### wrapi chain
- One job per step; `save:`/`append:` results to files; judge via `until`.
- Hybrid math: AI extracts (save to file) + `do: run` shell computes.
- Details: WRAPI.md section 5.

## EXCEPTIONS (batching allowed)

- The artifact is atomic by nature (minified bundle, binary, hash).
- A tool must parse the file complete to run at all.
- One logically inseparable operation (do not fragment it into noise).

## ANTI-PATTERNS

- Holding a whole deliverable in context, writing once at the end.
- Overwriting already-verified content instead of appending.
- Marking a plan item done before verification.
- Restarting an interrupted run instead of resuming it.
- Pinned to one flaky driver (use pool/auto + failover).

## THE LINE

SMALLEST ATOMIC CHANGE. FASTEST SAFE SUCCESSION. CONTINUOUS LIVE
PERSISTENCE. GRANULAR VERIFICATION. ZERO LOST PROGRESS.
