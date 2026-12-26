# HyperClusters ()

*Draft v1 · T-0190 · Sernik 2026-12-26 · repo ~/code/Research (private, T-0087)*

> Status: shallow draft. The task gave only the title "HyperClusters ()" with an empty subtitle, and instructed: *ask Sernik one closed question in SZTAB for the intended meaning before going deep.* This document therefore records (a) our working interpretation, clearly labeled as an assumption, (b) the SZTAB question to ask, and (c) the shallow scaffold we *can* write without that answer.

---

## 0. Status and the SZTAB question

The task's own rule: "ask Sernik one closed question in SZTAB for the intended meaning before going deep." That question is not answerable from this lane (no SZTAB, and questions are not sendable from here), so this doc stops shallow. **We must not go deep until the question is answered.**

**Proposed closed question for SZTAB (one question, closed form):**

> "For HyperClusters, do you mean: (A) a *federation of clusters* — multiple independent clusters (e.g. compute/GPU pools) interconnected over SzmelcNET into one logical heterogeneous super-cluster — or (B) a *hierarchical cluster-of-clusters within one deployment* — a single system that nests clusters (cluster of subclusters) for locality/management — or (C) something else (please specify in one line)?"

This is closed (A/B/C), short, and will unblock the doc.

---

## 1. Working interpretation (assumption, pending SZTAB)

Pending the answer, the most plausible reading given the context (Very-Distributed-Computing + SzmelcNET) is **(A): a federation of heterogeneous clusters over SzmelcNET** — treating each participating cluster as a *node* in a higher-level network, so the "network of networks" idea from SzmelcNET.md recurs at the cluster level. Everything below is written under that assumption and is clearly marked provisional.

---

## 2. Scaffold (shallow, under assumption A)

**HyperClusters = clusters-of-clusters: federated heterogeneous compute over SzmelcNET.**

Key notions (each is a placeholder to develop once the SZTAB answer lands):

- **Cluster as a first-class network node**: each cluster (a GPU pool, an HPC box, a browser-compute mesh, a Pi farm…) exposes a *capability descriptor* (resources, SLAs, cost, trust level) over SzmelcNET.
- **Federation, not union**: clusters keep their own schedulers, security, and policies; HyperClusters is an *inter-cluster* scheduling/negotiation layer on top.
- **Heterogeneity as a feature**: different architectures (CPU/GPU/TPU), different trust models, different incentives. The network must negotiate *capabilities* and *trust* explicitly.
- **The scheduling problem becomes a two-level federation**: intra-cluster scheduling stays local; inter-cluster placement is a *market/negotiation* problem (bids, SLA negotiation, data locality, failover).
- **Data locality**: moving work to data vs moving data to work; at cluster scale this is a hard constraint, not an optimization.
- **Trust across clusters**: clusters have reputations; cross-cluster tasks need attestation, signed results, and the same verification ladder as Very-Distributed-Computing — but now at coarser granularity.
- **Cross-cluster incentives**: interoperable accounting (credits/tokens) so a cluster that accepts foreign work is compensated; escrow/staking at the federation level.

**Architecture sketch (placeholder):**
