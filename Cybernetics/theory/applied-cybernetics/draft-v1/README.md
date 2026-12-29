# Applied Cybernetics — DRAFT v1 (unreviewed)

A second, independent draft of the Applied Cybernetics whitepaper, produced by a WrAPI agent and checked by the autopilot (SZTAB T-0088).
**The canonical paper stays [`../applied-cybernetics.md`](../applied-cybernetics.md) (v0).** This draft is kept for comparison and is not linked from the theory index.

| File | What |
|---|---|
| `applied-cybernetics-v1.md` | The draft paper (510 lines, 12 sections, 25 references) |
| `poc/` | Four standard-library-only PoCs, deterministic, no network |

## Reproduce

```sh
cd poc
for f in *.py; do python3 -I "$f"; done   # each prints "OVERALL: ALL CHECKS PASSED" and exits 0
```

Checked 2026-12-29: all four exit 0 with all checks passing; the printed numbers match the verification log of the WrAPI run
(PID/LQR closed-loop max |eig| 0.889034; replicator final hawk frequency 0.500000; meta-learning eta 0.3000→0.3452; autoscaler max replicas 14, breaker rejected 49/60).

Not yet verified: the bibliographic data of the references (only spot-checked for well-known titles), and the prose claims in sections 5–9 beyond what the PoCs compute.
