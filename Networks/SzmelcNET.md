# SzmelcNET — protocols & networks 101 (from the ground up, Sernik perspective)

*Draft v1 · T-0190 · Sernik 2026-12-26 · repo ~/code/Research (private, T-0087)*

> Status: draft. The "bridge to SzmelcNET design (T-0188/T-0189)" below is **provisional** — those specs were not readable from this lane, so every "in SzmelcNET we…" line is an inference from the task statement, not a quote. Verify against T-0188/T-0189 before finalizing.

---

## 0. Why a 101, and why from Sernik

Networks are usually taught as a taxonomy of vendors and acronyms. Boring. The useful way is the other direction: each layer is a *contract* that lets one level of abstraction pretend the chaos below it is a clean, ordered service. Mathematics is the study of exactly that move — finding the invariant that makes the mess tractable. So: networks 101 as a sequence of contracts, each one a small miracle of agreed-upon lies.

Absurdist aside #1: a network is a bunch of machines that have agreed to all lie to each other in the same way. The Internet is the largest known stable collection of mutually consistent lies.

---

## 1. Physical layer — the bits have to go somewhere

The physical layer is what the bits actually travel through: copper, fiber, radio, light, and increasingly, quantum-ish stuff we won't touch. The contract here is minimal: *deliver a stream of bits from A to B, best effort, no promises*.

Key math fact: a channel has a capacity. Shannon's theorem says the maximum rate at which you can push bits through a noisy channel is

  C = B · log₂(1 + S/N)

where B is bandwidth, S/N the signal-to-noise ratio. This is the first and maybe the most important "you can't cheat physics" result in networking. Everything above this layer is about making *use* of C; nothing can exceed it.

Crucial subtlety: physical-layer "bits" arrive with **errors** (noise, interference, clock drift) and without any notion of *order* or *who sent them*. Those are problems for higher layers.

What matters to SzmelcNET: whatever transport we sit on (wired, Wi-Fi, cellular, mesh radio, even sneakernet), the physical layer imposes a capacity budget. A compute mesh that tries to shuffle *data* the way it shuffles *tasks* will hit Shannon's wall fast. So: keep payloads small, compute local, move results not intermediates.

---

## 2. Link layer — "frames" and "neighbors"

The link layer takes raw physical bits and adds structure: it groups them into **frames**, adds addressing (MAC-style), and adds error detection (checksums/CRCs). Its contract: *deliver a frame between two directly-connected nodes on the same link, with high probability, detecting corruption.*

Key ideas:

- **Framing**: where does a frame start/end? Byte stuffing, length fields, preambles. The contract must define a boundary, else bits are just noise.
- **Error detection, not correction**: CRC catches that a frame is corrupted; retransmission fixes it (link-layer ARQ). Correction codes exist (FEC) but cost overhead; detection + retry is the classic bargain.
- **Multiple access**: if many nodes share one medium (Ethernet, Wi-Fi), you need arbitration — CSMA/CD historically, CSMA/CA in Wi-Fi, plus backoff. Collisions are a *protocol* problem, not a physics problem.
- **Topology**: a link is point-to-point (switch port), a bus, or a shared/contended medium. Switches make links unicast; hubs made them broadcast. Broadcast = everyone hears everything = a security and scaling problem (see §6).

Networks are built by wiring many links together with switches/bridges. The link layer does **not** know the whole network; it only knows "my link."

Absurdist aside #2: a switch is a very dumb post office that knows only which door each letter's neighbor lives behind. It has no map, no idea of the city, and it is precisely that stupidity that makes it fast.

What matters to SzmelcNET: link-layer contracts define *neighborliness*. Overlay/mesh design (T-0188/T-0189) starts here: who is "directly attached" to whom, and what does a frame mean between peers that are not physically adjacent? The overlay will re-use the notion: a logical link is also a "link layer" for the overlay.

---

## 3. Network layer (IP) — the "to" address and routing

The network layer's contract: *deliver a packet from ANY node to ANY node, across many hops, best effort*. The magic is **global addressing** (each node has an address in one namespace) and **routing** (each router decides, hop by hop, which neighbor to hand the packet to).

Core ideas:

- **Packet**: a self-contained unit with a header (dest address, src address, etc.) and payload. Stateless: each packet is routed on its own; no per-flow state required in the network.
- **Addressing**: hierarchical addresses (network prefix + host) make routing scalable — you aggregate routes ("toward 10.x.x.x go that way"), you don't need a route per machine.
- **Routing** = distributed shortest-path computation. Bellman-Ford (distance vector) and Dijkstra (link state, e.g. OSPF) are the classics. The interesting math: each node only knows its neighbors, yet the *system* converges to globally-correct paths — a consensus problem in miniature.
- **Best effort**: IP makes no guarantees about delivery, order, or duplication. Packets can be dropped, reordered, duplicated. This is a feature: it keeps routers simple and lets the network absorb failure.
- **Fragmentation/reassembly** and **TTL** (hop limit) are the boring-but-necessary details: a packet must fit the smallest link in its path, and must not loop forever.

The "Internet layer" in the OSI-ish stack is this. Above it, TCP/UDP; below it, link.

Absurdist aside #3: IP is a postcard. You write an address, drop it in the slot, and hope. It may arrive, arrive twice, or arrive in the wrong order. The postal service does not care about your feelings, and that is exactly why it works at all.

What matters to SzmelcNET: if SzmelcNET is an overlay, the underlay is likely IP (or a mesh radio network that also speaks IP-ish). The overlay inherits best-effort: it must assume packet loss, reordering, and duplication *by design*, not treat them as bugs. Message IDs, idempotent handlers, and retries are not optional.

---

## 4. Transport layer (TCP/UDP) — "sessions" and "reliability"

The transport layer sits above IP and provides *end-to-end services to applications*. Two canonical contracts:

- **UDP**: datagram service. Message boundaries preserved, no delivery/order guarantees, no connection. Cheap, low-latency, minimal.
- **TCP**: byte-stream, connection-oriented, reliable, in-order, with congestion control. It "fixes" IP's best-effort for applications that want a stream.

Key math/mechanics of TCP:

- **Segments + sequence numbers**: ordering and duplication detection via sequence space.
- **ACKs and retransmission (ARQ)**: timer-based retransmit on missing ACK; fast retransmit on duplicate ACKs. "Reliability" = retry + dedup, nothing more.
- **Flow control**: receiver advertises a window (don't overrun my buffer).
- **Congestion control**: the network's shared resource is *not* bandwidth per se but buffer+link state. TCP infers congestion from loss (or ECN) and scales its sending rate: slow start, additive increase/multiplicative decrease (AIMD). This is a distributed control loop whose stability is a real dynamical-systems question. Reno/CUBIC/BBR are different answers to the same problem: *how do I estimate the fair rate without a central planner?*
- **Connection establishment**: the famous three-way handshake (SYN, SYN-ACK, ACK) — because IP is stateless and untrusted, the endpoints must stage a little dance to agree on sequence numbers (and, later, to do crypto, §6).

UDP is what games, voice, DNS, and much of P2P use: you'd rather drop a frame than wait for a retransmission, and you can build your own reliability on top anyway.

Absurdist aside #4: TCP is the friend who keeps asking "are you sure?" until you stop replying. UDP is the friend who shouts once and moves on. Both are correct; they're correct about different things.

What matters to SzmelcNET: P2P overlays live on UDP (or QUIC, which is crypto+reliability on UDP) because they need low latency and control. The overlay's own reliability layer then re-implements only the *parts* of TCP it actually needs — most P2P protocols need a tiny reliable channel, not the full battlefield. QUIC deserves a mention: it's effectively "TCP done again, but with TLS inside and no head-of-line blocking per-stream."

---

## 5. Application layer + the stack as a "contract hierarchy"

The **application layer** is where the actual product lives: HTTP, DNS, SSH, email, and SzmelcNET's own protocols. The layered model's whole point: an application should only care about the contract of the layer directly beneath it, not about copper or routers.

Design lesson (Sernik voice): **a layer is a contract; the contract is the abstraction; the abstraction is the math.** When designing a protocol, write down the *contract first* — what does the layer promise, what does it not promise, what are the failure modes? Everything else (headers, state machines, wire format) is derivative.

Failure-mode table (the part people skip):

| Layer | Can fail how? | What handles it? |
|---|---|---|
| Physical | noise, loss, interference | link-layer FEC/retry |
| Link | corrupted frames, collisions | CRC, ARQ, backoff |
| Network | loss, reorder, duplication, TTL expiry | transport (or app) |
| Transport | congestion, half-open connections, port exhaustion | TCP/QUIC mechanics, app timeouts |
| Application | peer gone, protocol version skew, auth failures | app logic + design |

The rule: **each layer may rely only on its own contract — and must survive the failures the layer below does not promise to prevent.** If the underlay is best-effort, the overlay must be loss-tolerant. Hoping is not a protocol.

---

## 6. Overlay / mesh networks

An **overlay network** is a network *on top of* a network: nodes are connected by **virtual links** that may traverse many physical links (or non-network hops like "run this on another machine"). Classic examples: P2P file sharing (BitTorrent's DHT and peer mesh), Tor (circuit overlay), VPNs, and peer-to-peer chat/mesh.

Key concepts:

- **Virtual topology vs physical topology**: overlay edges are arbitrary; they exist because the protocol says they exist. Topology control (who connects to whom) is a *design choice*, not a given. This is where random graphs, small-world graphs, and degree distributions come in — this is real math you can tune: connectivity thresholds (Erdős–Rényi phase transition), diameter, resilience to node failure.
- **Gossip / epidemic protocols**: in a mesh without central coordination, information spreads like infection: each node periodically tells random neighbors what it knows, and they tell others. Simplicity + robustness. The math: rumor spreading, epidemic thresholds, convergence time. Absurdist aside #5: gossip protocols are literally the office rumor mill, formalized. The office rumor mill is robust exactly because it is redundant, unsynchronized, and unoptimized.
- **DHT (Distributed Hash Table)**: e.g. Kademlia — a structured overlay that maps keys to nodes via a distance metric (XOR). The magic: each node keeps O(log n) routing entries, and a lookup costs O(log n) hops. That is the canonical "cluster-free, scalable, decentralized" data structure. If SzmelcNET needs to find a node, a service, or a resource without a central registry, a DHT is the default answer.
- **Mesh routing**: if the overlay is itself a routing problem (not just an addressing one), you get mesh routing protocols: proactive (each node knows full topology), reactive (AODV-style, find-on-demand), and hybrid. For a compute mesh, *reactive/flooding* approaches are wasteful; better to keep a lightweight logical topology with a few long-range links (small-world) so any node can reach any node in few hops.
- **NAT traversal**: in the real world, most nodes are behind NATs and don't have public IPs. P2P overlays need hole punching (STUN-style), relay fallback (TURN-style), or a rendezvous server. This is a *deployment* reality that shapes everything: you cannot assume every node can be dialed directly.

Overlay trust model: overlay nodes are usually **not** mutually trusted. That leads straight to §7.

What matters to SzmelcNET: SzmelcNET is described as an overlay/mesh network (T-0188/T-0189). The design questions the 101 raises, to carry into those tasks:

1. What is the *logical topology* (random, small-world, structured DHT, hierarchical)?
2. How does a new node *join* (rendezvous, bootstrap peers, DHT seed)?
3. How do messages *route* (per-hop next-hop tables, source routing, gossip)?
4. How does the overlay *heal* when nodes churn?
5. What is the *addressing* scheme in the overlay (node IDs, capability addresses, content hashes)?

---

## 7. P2P: the topology of peers

P2P = peers are clients and servers at once; no privileged central server. The 101 facts:

- **Why P2P**: resilience (no single point of failure), scalability (resources grow with participants), autonomy, low cost. The cost: no central authority for identity, security, or coordination.
- **Churn**: nodes join/leave constantly. Any protocol must treat membership as *fluid*. This is the defining P2P problem; distributed systems people call it membership/group management.
- **Consensus vs. coordination**: in a P2P system without a leader, decisions need distributed consensus (Raft, Paxos) — or you avoid needing consensus entirely by designing protocols that are *eventually consistent* (gossip, CRDTs).
- **Bootstrapping**: how does a new node find the network? Bootstrap nodes, DNS, hardcoded peers, DHT. Cold start is a real problem.
- **NAT/churn again**: see §6.
- **Incentives**: P2P works only if peers have a reason to contribute (see Very-Distributed-Computing doc for the full treatment).

The math of P2P is mostly graph theory + probability: degree distributions, connectivity, random walks, and epidemic spreading. When designing, ask: *what graph, what churn model, what failure rate, what latency distribution?*

---

## 8. Auth — identity, authentication, authorization, trust

The network layer 101 "auth" story, in four clean pieces:

- **Authentication (who are you?)**: proving identity. In a network, this is *keys*, not passwords (passwords are shared secrets sent over the wire — a smell). Modern answer: public-key cryptography. Sign a challenge, prove you hold the private key.
- **Identity**: what is an identity *in a P2P network*? Usually a public key (or its hash). This gives you self-sovereign identity: you *are* your key; you can generate identities freely. The downside: Sybil attacks — one actor generates a million identities. Mitigations: proof-of-work, proof-of-stake, resource-based identity, or trusted/verified entry (see below).
- **Authorization (what may you do?)**: once authenticated, what can you do? In a decentralized system this is either capability-based (a token grants a specific action; carry it with you) or policy-based (rules evaluated somewhere). Capabilities fit P2P well: *possession* of a token is the authorization; no central check needed.
- **Confidentiality & integrity**: encryption (hide content) and signatures/MACs (detect tampering). TLS/QUIC give you both on the wire. In an overlay, you often want end-to-end encryption between peers, not just hop-by-hop.

Distributed trust patterns:

- **Web of trust** (PGP-style): trust is delegated peer-to-peer; your trust in a key comes from who vouches for it. Decentralized, but slow and socially gated.
- **PKI with a root**: central CAs sign certificates. Simple, but gives a central authority — acceptable for bootstrapping, wrong as the whole answer.
- **TOFU (trust on first use)** (SSH-style): accept the key the first time you see it, pin it. Simple, works, vulnerable to first-contact MITM.
- **DHT-based key registries / decentralized identifiers (DIDs)**: identities live in a decentralized registry; you resolve a DID to a verification key. Pair with verifiable credentials to get authz without a central server.
- **Threshold/collective signatures**: for federation, you may want a group of nodes to sign jointly (BLS threshold signatures, multi-signatures) — a natural fit for "clusters of clusters."

For SzmelcNET specifically, the important design rule (Sernik voice): **authenticate identity, authorize *capabilities*, encrypt end-to-end, and treat the underlay as hostile.** In a compute mesh, every node that sends you work must prove it is authorized to, and every node that returns results must prove it is the one that ran it (see Very-Distributed-Computing: signing results, reproducible builds, spot-checks).

---

## 9. SzmelcNET design bridge (provisional)

The task says to tie this 101 to SzmelcNET design (T-0188/T-0189). From the description alone, the following *provisional* mappings are reasonable — verify against the real specs:

- **Physical/link**: whatever underlay exists (IP over broadband, mesh radio, etc.). SzmelcNET should assume loss, delay, and NAT on day one.
- **Overlay/mesh**: SzmelcNET sounds like a P2P mesh of user-controlled nodes. The 101 suggests: small-world logical topology + gossip for membership + a DHT for resource discovery + signed, end-to-end encrypted messages. Flooding/anonymous broadcast should be avoided except at small scale.
- **P2P**: peers are both providers and consumers of compute; churn is the norm; eventual consistency rather than consensus unless a specific decision truly needs it.
- **Auth**: identities = public keys, capabilities for authorization, end-to-end encryption, and an explicit anti-Sybil/anti-abuse stance (which leads to the ethics/incentives discussion in the VDC doc).

Absurdist aside #6: a network where every node has a key but no one ever verifies anything is like a building with doors but no locks. A dict where every door has a lock but no key distribution is a museum of locked doors. You need *both*, and the design of the key distribution is the design of the trust.

---

## 10. One-page cheat sheet

- Physical: Shannon capacity C = B·log₂(1+S/N); bits arrive noisy and unordered.
- Link: frames + MAC + CRC + arbitration; correctness *on one link only*.
- Network: packets, global addressing, hop-by-hop routing (Bellman-Ford/Dijkstra), best effort — everything above must survive loss/reorder/duplication.
- Transport: UDP (datagram, cheap) vs TCP (stream, reliable, congestion control via AIMD); QUIC = modern UDP+reliability+crypto.
- Application: you only talk to the layer below you; write contracts first.
- Overlay: virtual topology over the real one; topology choice is math (connectivity, diameter, churn); gossip + DHT are the workhorses; NAT is a fact of life.
- P2P: churn is the defining property; avoid consensus when you can; incentives keep it alive.
- Auth: keys = identity; capabilities = authorization; end-to-end encryption; the underlay is hostile; Sybil is the ambient threat.

---

*Sources: this doc is written from the author's own networking knowledge (standard layered-model textbook material). External sources were not accessible from this lane; the T-0188/T-0189 bridge is provisional and flagged as such. See VERIFY.md for check results and non-runnable repo steps (make index / make check / PR).*
