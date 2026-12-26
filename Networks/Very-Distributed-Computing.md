# Very-Distributed-Computing — clients as computation nodes via web-engine rendering

*Draft v1 · T-0190 · Sernik 2026-12-26 · repo ~/code/Research (private, T-0087)*

> Status: draft. Uses standard web platform knowledge (WebAssembly, WebGPU, Web Workers). No internal sources (`mem search`, ATOMIC digests, `~/.important/compute/`) were reachable from this lane; any "per Sernik" claim in the repo is not quoted here.

---

## 0. The idea in one paragraph

Take the browsers people already have open. Use the rendering engines inside them (JS engines, WebAssembly, and — where available — WebGPU) as general computation engines. A central "task broker" shards a big job into small tasks and sends them to many client nodes (browser tabs, Web Workers, WASM sandboxes). Each node computes its piece inside its sandbox and returns a result. The broker verifies the untrusted results (redundancy, spot-checks, checksums, restricted problem shapes), pays out incentives, and never — ever — mines covertly or uses a client's machine without informed consent.

Why "Very-Distributed": it is the extreme end of the spectrum — not a data center, not even a volunteer cluster of installed agents, but *transient, user-owned, already-running web clients* doing real compute for a fraction of a second to a few seconds each.

---

## 1. The web engine as a compute substrate

What actually runs on a client:

- **JavaScript engines**: V8, SpiderMonkey, JavaScriptCore. JIT-compiled; fast for scalar work; single-threaded per context. Not great for heavy numeric loops, but fine for a huge class of tasks.
- **Web Workers**: true threads (separate OS threads) with message-passing (postMessage). They give you parallelism *within* one browser, but the real scaling is across clients.
- **WebAssembly (WASM)**: a portable low-level bytecode that browsers execute near-natively. You compile C/C++/Rust/Go to WASM and get ~native or near-native speed for compute (with SIMD, thread proposals, etc.). This is the workhorse for "serious" client compute. WASM also runs in **workers**, so you can combine WASM + worker = parallel native-speed compute in a tab.
- **WebGPU**: the modern browser GPU API (replaces WebGL for general compute). Gives access to GPU shaders/compute pipelines from JS — real SIMT parallelism (thousands of threads). Browser support is still rolling out; must be feature-detected. For tasks that map to GPUs (matrix ops, hashing, some ML), WebGPU is a *massive* multiplier.
- **SIMD / threads (proposals)**: WASM threads + shared memory (SharedArrayBuffer) can unlock multicore in one page — with the caveats of cross-origin isolation (COOP/COEP headers) that many sites won't set. Conservatively assume single-core per worker unless you control the deployment.

Practical reality check: you can't rely on WebGPU everywhere; you can't rely on multi-threaded WASM everywhere. A robust design must have a **fallback ladder**: WebGPU → WASM+worker → JS fallback → "this client declines" (eligibility).

Absurdist aside #1: the web was built to show pictures of cats; we are using its rendering engines to do multiplication. The cat pictures still work.

---

## 2. Task sharding: the broker's core discipline

**Sharding** = splitting a computation into independent (or nearly independent) pieces, each small enough for one client to do in a bounded time.

Design rules:

- **Coarse enough to amortize overhead**: each task should take *seconds*, not microseconds. Overhead per task (network + sandbox setup + result verification) is roughly constant; below ~0.5–1 s of compute, overhead dominates.
- **Fine enough for load balancing**: if a task takes an hour, you can't migrate it and you wait on one node. Split so that no single client is a critical path.
- **Deterministic by default**: a task whose output is verifiable *offline* (e.g., hash, checksum, known test vector, reproducible seed) is infinitely easier to verify. If your problem is inherently non-deterministic, you must add structure (see §4).
- **Idempotent results**: retries must be safe. A task that, when run twice, gives the same answer is retry-safe; design for that.
- **Payload minimization**: send the *program* (code, WASM module) once and the *data* in small chunks. Never send the program per-task. (This is also a bandwidth courtesy to the client.)

Sharding strategies:

- **Embarrassingly parallel**: independent chunks (e.g., rendering a frame range, hashing strings, evaluating a Monte Carlo batch, computing per-row scores). Trivial to shard; verification per chunk.
- **Map-reduce style**: map over chunks, then a *reduction* step aggregates partial results. The reduction may run on the broker or on a trusted/verified node. The reducer itself must be part of the verification story.
- **Pipeline/task-graph**: a DAG of tasks with dependencies. More complex; needs a scheduler that tracks dependencies. For a first version, avoid unless necessary.
- **Repetition/shots**: for stochastic problems, run the same task with different seeds; average/median results. This doubles as verification.

The math of sharding: a load-balancing problem. If tasks have a distribution of durations (e.g., exponential), the expected makespan depends on the number of workers and the scheduler. Rough rule: keep task granularity ~1–2 orders of magnitude smaller than your target latency for the whole job, and use work-stealing or a "pull" model (clients pull work when ready) rather than push — pull naturally adapts to heterogeneous, churning clients.

---

## 3. Verification of untrusted results (the hard part)

Clients are untrusted: they may be buggy, malicious, or just trying to get paid for nothing. Verification is the crux of the whole concept.

Standard techniques, in increasing order of strength:

1. **Repetition (n-version / majority)** — run the same task on k nodes; take the majority (or median). Cost multiplier k; protects against random errors and a minority of cheaters. With k=3 you catch single random faults; with k=5 you tolerate up to 2 wrong. Only works if the task is *deterministic* (same input → same output).
2. **Spot-checks / audits** — randomly re-run a fraction (e.g., 5–10%) of tasks on trusted nodes (or on the broker). If an audited task is wrong, penalize the client (revoke reputation, withhold incentives). This is cheap: adds ~5–10% overhead, and the threat of audit keeps most cheaters honest if you also do (3).
3. **Checksums / cryptographic commitments** — require each node to submit a *commitment* (hash of result) before revealing the result, or submit signed results. This prevents "harvesting" attacks where a cheater waits for other nodes' results and copies them. Combined with timeouts, it prevents lazy copying.
4. **Input/output tests / test vectors** — embed a few known-answer tests (KATs) in each task batch. If a node fails a KAT, distrust it. Excellent cheap filter; recommend for every batch.
5. **Proof-of-work-style (only as verification aid)** — for some tasks, you can make the *act of computing* prove effort (e.g., a hash chain with a target difficulty). This verifies that the node spent CPU time, but *not* that it did your task. Use it as a sybil/anti-spam measure, not as correctness.
6. **Verifiable computation (zk/SNARKs, etc.)** — in principle, a node could submit a *proof* that it computed f(x)=y correctly, verifiable in microseconds. In practice, the overhead of generating such proofs is large, and the tooling is heavy — not for a general-purpose volunteer mesh today. Note as future work.
7. **Redundant coding (MDS/Reed-Solomon style)** — for certain linear computations, you can encode tasks so that any subset of results lets you reconstruct the full answer and *detect* which nodes lied (error correction over the results). Rarely applicable to arbitrary compute, but a beautiful math idea when it is.
8. **Reputation systems** — long-run history of a node's verified performance. A cheater who wastes your time pays a reputation cost. Combine with (2) and (3): audit rate scales inversely with reputation.

The practical recipe (recommended baseline):

- Split into tasks; for each task, define a deterministic canonical form.
- Send each task to **≥3 nodes** (majority) when determinism holds.
- Include a handful of KATs in every batch; fail-fast on KAT errors.
- Randomly spot-check a subset of tasks on a trusted verifier.
- Require signed submissions with commitments, with a reveal phase, to stop copying.
- Track reputation; gate future payouts on it.

What verification *cannot* do: prove correctness of code you didn't ship. The broker ships the *exact* WASM module (with a known hash); the node runs that module. If the node runs something else, only redundancy/audits catch it. This is why shipping a canonical, deterministic, hash-pinned artifact matters: it makes "did you run what I asked" a *checkable* question in the first place.

Absurdist aside #2: verification is the difference between hiring someone to paint your house and hiring three people, then checking the corners. You don't trust painters; you trust the *corners*.

---

## 4. Making tasks verifiable: problem shaping

If you design the *problem* to be verifiable, everything gets easier:

- **Deterministic, reproducible execution**: fix the runtime, the seed, the float rounding mode, the library versions. Pin the WASM module by hash. Publish the exact command line.
- **Canonical inputs**: define a canonical byte representation of inputs so that "same input" is unambiguous.
- **Result = value + metadata**: have the node return the result plus a log of its execution (timing, nonces, checksums of intermediate steps). Cheap audit trail.
- **Self-checking tasks**: where possible, arrange that a node *must* compute something that is easy to check (e.g., output includes a hash of the input, or a checksum of a large intermediate that the verifier can cheaply recompute).
- **Inverse checks**: for invertible operations (e.g., encode/decode, compress/decompress, hash preimage chains), check f⁻¹(f(x)) = x. For ML-ish tasks, you can check a few *probe* numbers cheaply (e.g., the sum of outputs, a few sample outputs) — statistically weak but effective as a filter.

The correct mental model (Sernik voice): **make the verifier's job cheaper than the worker's.** If verification is as expensive as computation, you've gained nothing. Redundancy costs k×; audits cost ε; KATs cost ~0; pins cost ~0. Design the verification budget first.

---

## 5. Incentives

People won't donate CPU for free at scale. The incentive layer is a protocol, not a gesture.

Mechanisms:

- **Pay-per-verified-task (micro-payments)**: pay per accepted, verified result. The accounting unit can be tokens/credits/money — the *protocol* is the same: *submit → verify → credit*.
- **Reputation systems** (see §3): a node's history affects its future eligibility, payout rate, and audit rate. Reputation is itself a tokenized/credentialed asset in a P2P/mesh context.
- **Tiered trust / staking**: to receive high-value tasks, a node stakes collateral (escrow). If caught cheating, stake is slashed. This makes cheating *economically irrational* — a game-theoretic guarantee, not just a moral one.
- **Bounties / competitions**: some tasks (e.g., finding a better solution, breaking a benchmark) are one-shot; pay the winner.
- **Donation mode**: a "donate my idle CPU" tier with no pay, for good-will compute (folding-style). Fine to offer, but not the growth engine.
- **Anti-freeriding**: a node that always takes work but never contributes is a free-rider. Gossip/network-level rules (only serve peers who contribute) or broker-level rules (only accept work from nodes with contribution history) handle this.

Critical design principle: **incentives must be *provably tied* to verified work.** Paying for unverified results invites fraud, which then forces expensive verification, which then makes the whole thing uneconomic. Verification first; payment second.

---

## 6. Ethics and consent — the non-negotiables

This section is a red line, stated as clearly as possible.

- **Informed consent, always.** A client that joins must explicitly opt in, with a clear notice: what runs, what resources are used (CPU/GPU/battery/bandwidth), what data leaves the machine, and how to stop at any time. No "invisible" compute.
- **No covert mining. Ever.** Using a visitor's CPU/GPU to mine cryptocurrency without explicit, informed, ongoing consent is theft of electricity and hardware, wastes the user's energy, and is a reputational and legal disaster. It is *expressly forbidden* in this design. (This instruction is quoted from the task statement and is treated as a hard constraint of the work.)
- **No free-loading on the user's battery/bandwidth**: default to "only when idle" or "only when on power" modes; respect battery saver, low-power, and data-saver settings. A compute client should be a good citizen of the machine it runs on.
- **Data minimization**: send the least data needed; prefer computation over data transfer. Do not exfiltrate or inspect unrelated user data; the sandbox should never see the user's other tabs/files.
- **Sandboxing**: run all work in a Web Worker / WASM sandbox; the worker has no access to the page's DOM, cookies, or storage beyond what you explicitly expose. No privileged APIs (no filesystem, no network beyond CORS-approved calls).
- **Opt-out and revocation**: stopping must be instant and complete; no "finish this task first" lock-in.
- **Disclosure**: if you use a user's device, tell them, and be transparent about who pays and what for.
- **Legal/ToS**: many ISPs and jurisdictions have fine print about running compute on consumer connections; the project must surface these risks and not bury them.
- **Vulnerability/abuse surface**: an open compute mesh is an attack surface — malicious *clients* can send hostile payloads to *your* broker (input bombs, zip bombs, parser exploits), and malicious *brokers* could try to abuse clients. Both directions need hardening: sandbox the client side, and sanitize/limit everything a broker sends to a client.

Absurdist aside #3: the difference between a volunteer compute network and a botnet is consent, transparency, and a stop button. That is not a small difference; it is the entire difference.

---

## 7. Reference architecture sketch
