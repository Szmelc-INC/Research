# Applied Cybernetics: Feedback, Self-Regulation and Meta-Regulation in Mathematics, Software and Machine Learning (Working draft v0)

> **Working draft v0.** Written unattended by the Szmelc autopilot (SZTAB T-0090, part of
> T-0088) for Sernik's review. All numbers in Section 7 come from the PoC scripts in `poc/`, which are
> rerun with `make poc` and write `results/*.json`. The bibliographic data of every reference was checked
> on 2026-12-26 against publisher, registry or library records. See Section 10 for how, and for what is
> still missing.

## Abstract

Cybernetics is the study of systems that steer themselves by comparing what they sense with what they
want and acting on the difference. That one idea, the closed feedback loop, now runs most of computing,
often without the name. A gradient step is a feedback correction. A TCP sender is a regulator. A
Kubernetes controller is a reconciliation loop. A learning-rate schedule is a controller wrapped around
another controller. This paper collects the mathematics that these loops share. It covers the
closed-loop equations, stability conditions, the hard limits (Bode's sensitivity integral, the gain
ceiling set by dead time, Ashby's law of requisite variety) and the theory of *loops that regulate
loops*: ultrastability, adaptive control, double-loop learning and second-order cybernetics. It then maps
these ideas onto software engineering and machine learning, and backs the central claims with three small
runnable proofs of concept and two studies over 200 seeds, with 40 automated checks:

1. P/PI/PID control with a load disturbance, a dead-time gain ceiling and an Ashby homeostat;
2. learning-rate controllers that find the stability edge $2/\lambda_{\max}$ of gradient descent with no
   Hessian knowledge;
3. AIMD congestion control, which reaches fairness from one bit of feedback.

The working thesis: *every persistent system is a regulator, and designing one means choosing its loops:
what is sensed, what is compared, what acts, how fast, and who regulates the regulator.*

## 1. Introduction

Wiener named the field, defining it as "the entire field of control and communication theory, whether in
the machine or in the animal" [Wiener 1948, Introduction].
Ashby gave it its most general form: its subject matter is "the domain of 'all possible machines'", and
regulation is its central problem [Ashby 1956, S.1/3; Part III]. The field later split into control engineering, systems theory, operations research,
neuroscience and AI. Each kept part of the vocabulary and lost track of the others.

Three trends make a unified, *applied* view useful again:

- **Software became a control system.** Autoscalers, congestion control, rate limiters, circuit
  breakers, SRE error budgets, CI gates and reconciliation-based orchestrators are all closed loops with
  sensors, setpoints and actuators. Their outages follow the classic control failures: oscillation,
  windup, positive feedback and stale sensors [Hellerstein et al. 2004; Bronson et al. 2021].
- **Machine learning is feedback all the way down.** An optimizer is a discrete-time dynamical system
  driven by an error signal. Adaptive optimizers and learning-rate controllers form a second loop around
  it. Reinforcement learning closes a loop through an environment. Training on model-generated data
  closes a loop through the world, and that loop can run away [Shumailov et al. 2024].
- **Autonomous agents need self-regulation.** LLM agents that act for long stretches without a human
  must sense their own state, budget and errors, and correct course. That is a cybernetic problem first
  and a prompting problem second (Section 5.5).

This draft aims for breadth with honest depth. Section 2 fixes the vocabulary and the canonical loop
equations. Section 3 covers the hard limits. Section 4 formalises meta-regulation. Sections 5 and 6 map
the theory to software and ML. Section 7 presents the PoCs. Section 8 condenses everything into design
rules, and Section 9 lists open questions.

## 2. The canonical loop

### 2.1 Elements

A regulated system has a **plant** with state $x$, a **sensor** reading output $y$, a **reference**
(setpoint) $r$, a **comparator** forming the error $e$, a **controller** computing an action $u$ and an
**actuator** applying it, while a **disturbance** $d$ pushes the other way:

$$
\dot x = f(x, u, d), \qquad y = h(x) + v, \qquad e = r - y, \qquad u = \mathcal{K}(e),
$$

where $v$ is sensor noise. Feedback is **negative** when the action reduces the error (regulation,
homeostasis) and **positive** when it amplifies the error (growth, runaway, lock-in). Most interesting
systems contain both kinds.

### 2.2 Linear closed loop, sensitivity and the waterbed

For a linear plant $P(s)$ and controller $C(s)$, define the loop transfer function $L = PC$. The
closed-loop maps from reference to output and from output disturbance to output are

$$
T(s) = \frac{L(s)}{1 + L(s)}, \qquad S(s) = \frac{1}{1 + L(s)}, \qquad S(s) + T(s) = 1 .
$$

$S$ is the **sensitivity**. Wherever $|L| \gg 1$, disturbances and plant variations are suppressed by a
factor $|S| \approx 1/|L|$. That is the whole point of feedback: high loop gain buys robustness to things
the designer did not model [Åström & Murray 2008, p. 3]. The identity $S + T = 1$ is the first constraint: you
cannot suppress disturbances ($S \approx 0$) and reject sensor noise ($T \approx 0$) at the same
frequency.

### 2.3 PID: the workhorse

The proportional–integral–derivative law

$$
u(t) = K_p\, e(t) + K_i \int_0^t e(\tau)\, d\tau + K_d\, \frac{de}{dt}
$$

reacts to the present (P), the accumulated past (I) and the predicted future (D) of the error. Two
facts matter in practice.

**Proportional control leaves an offset.** For a plant with DC gain $K$, a load disturbance $d$ entering
at the plant input and a unit step reference, the steady state of a P loop satisfies
$y = K(K_p(1 - y) + d)$, so

$$
e_{ss} = \frac{1 - K d}{1 + K K_p}. \qquad (1)
$$

**Integral action removes the offset.** In steady state $\dot u = K_i e$ must vanish, so $e_{ss} = 0$ for
any constant disturbance. This is the simplest instance of the **internal model principle**: a regulator
rejects a class of disturbances exactly only if it contains a model of the signal generator of that class.
An integrator models constants [Francis & Wonham 1976]. PoC A (Section 7.1) checks Eq. (1) to three
decimals and confirms zero offset under integral action.

Real controllers also need **anti-windup**: when the actuator saturates, the integrator keeps
accumulating error it cannot act on, and the loop overshoots badly once it leaves saturation. They also
need a **filtered derivative**, because D amplifies sensor noise.

### 2.4 Stability: Lyapunov and contraction

A loop is useful only if it is stable. Two tools cover most cases.

- **Lyapunov.** If a function $V(x) > 0$ exists with $\dot V = \nabla V \cdot f(x) < 0$ for $x \ne x^*$,
  then the equilibrium $x^*$ is asymptotically stable. $V$ acts as an "energy" that the loop always
  dissipates [Khalil 2002].
- **Contraction (discrete time).** If an update $x_{k+1} = g(x_k)$ satisfies
  $\|g(a) - g(b)\| \le q \|a - b\|$ with $q < 1$, then it has a unique fixed point and converges to it
  geometrically (Banach). Every iterative algorithm that "settles" (Newton's method near a root, value
  iteration, gradient descent on a strongly convex function with a small enough step) is a contractive
  feedback loop.

For a linear loop $\dot x = A x$, stability means every eigenvalue of $A$ has a negative real part. For
$x_{k+1} = M x_k$ it means every eigenvalue of $M$ lies inside the unit circle. The homeostat in
Section 7.1 and gradient descent in Section 6.1 both reduce to these conditions.

### 2.5 Estimation is feedback too

A regulator can only act on what it believes about the plant. The Kalman filter corrects its belief with
the **innovation**, the gap between the observed and predicted measurement:

$$
\hat x \leftarrow \hat x + K\,(z - H \hat x),
$$

which is a feedback loop on belief rather than on the world (Kalman himself notes that the optimal filter
"is a feedback system" [Kalman 1960, remark (m) after Theorem 3]). Stochastic approximation has
the same shape. The Robbins–Monro iteration

$$
\theta_{n+1} = \theta_n - a_n\,(Y_n - \alpha), \qquad \sum_n a_n = \infty, \quad \sum_n a_n^2 < \infty,
$$

finds the root of an unknown, noisy function by steering on noisy error samples [Robbins & Monro 1951].
SGD and temporal-difference learning are its descendants [Sutton & Barto 2018, pp. 33, 124].

## 3. Hard limits

Feedback is not free. Four results set the boundaries of what any regulator can do, whatever its
cleverness.

### 3.1 Bode's sensitivity integral (the waterbed effect)

For a stable closed loop whose loop transfer function has relative degree at least two and open-loop
right-half-plane poles $p_k$,

$$
\int_0^\infty \ln |S(i\omega)|\, d\omega = \pi \sum_k \operatorname{Re}(p_k) \;\ge\; 0 .
$$

Pushing sensitivity down at some frequencies pushes it up at others, like pressing on a waterbed. An
unstable plant makes the trade-off strictly worse. Bode proved the zero-sum case, for a single-loop
amplifier of more than one stage [Bode 1945, §13.6, p. 285]; the form with unstable poles is Theorem 11.1
of [Åström & Murray 2008, p. 336]. In software terms,
an autoscaler tuned to react instantly to load spikes amplifies noise and oscillates, and one tuned to
ignore noise reacts late to real spikes. No tuning removes the trade-off. It can only move it.

### 3.2 Dead time caps the gain

A pure delay $e^{-Ls}$ adds phase lag $\omega L$ without changing magnitude. For a first-order plant with
dead time, $P(s) = K e^{-Ls}/(\tau s + 1)$, under P control the loop loses stability at the frequency
$\omega_u$ where the phase reaches $-\pi$, and the gain there sets the ceiling:

$$
\omega_u L + \arctan(\omega_u \tau) = \pi, \qquad K_{p,u} = \frac{\sqrt{1 + \omega_u^2 \tau^2}}{K}. \qquad (2)
$$

Without delay the same plant tolerates any gain. With delay, more aggression eventually makes it
oscillate and then diverge. This is the formal reason why stale metrics, slow deploys and long feedback
cycles destabilise organisations and services. The classic remedies are less gain, a faster sensor, or
a model that predicts across the delay (the Smith predictor [Smith 1957]). PoC B verifies Eq. (2) by
simulation just below and just above $K_{p,u}$.

### 3.3 The law of requisite variety

Ashby's law states that only variety in the regulator can absorb variety in the disturbances. In
entropy form, with $D$ the disturbances, $R$ the regulator's responses and $O$ the outcomes,

$$
H(O) \;\ge\; H(D) - H(R) .
$$

To hold the outcomes in a narrow band (small $H(O)$), the regulator needs at least as much response
variety as the environment has disturbance variety [Ashby 1956, S.11/7–11/8]. The entropy bound is the
minimum Ashby derives when each response maps distinct disturbances to distinct outcomes and $R$ is a
determinate function of $D$. This is a counting argument with
direct engineering content. A rate limiter with one threshold cannot handle traffic with many different
shapes. A test suite cannot detect failure modes it has no assertion for. An agent with three tools
cannot handle a fourth kind of problem.

### 3.4 The good regulator theorem

Conant and Ashby proved that, under their assumptions, the simplest optimal regulator of a system must
be a *model* of that system: its behaviour is a function of the system's states [Conant & Ashby 1970].
Optimal regulators that are not models can exist, but they are unnecessarily complex.
Together with the internal model principle (Section 2.3) this gives a strong design heuristic: *the
quality of a regulator is bounded by the quality of the model it embodies, whether explicit or
implicit.* Model-free reinforcement learning, for example, still learns an implicit model in its value
function.

## 4. Loops that regulate loops

A first-order loop regulates an output toward a fixed setpoint with fixed gains. Living systems,
organisations and learning machines also change their own gains, structure and goals. That is the domain
of meta-cybernetics.

### 4.1 Ultrastability: Ashby's homeostat

Ashby's homeostat was four coupled electromechanical units. Each one's main variable, the deviation of a
magnet, had to stay within bounds. When it diverged too far, a **uniselector** stepped the unit's input
parameters through settings taken from a table of random numbers, and kept stepping until the whole
system found a stable configuration again [Ashby 1952, S.8/8, pp. 93–96]. In an organism the bounds
surround the normal values of its **essential variables**, those that matter for survival [Ashby 1952,
S.3/14; p. 105]. The machine has two loops:

$$
\underbrace{\dot x = A(\theta)\,x + E\,x}_{\text{first-order loop (fast, continuous)}}, \qquad
\underbrace{\theta_i \leftarrow \text{random} \;\text{ if } |x_i| > B}_{\text{second-order loop (slow, step function)}},
$$

where $E$ is the environment's coupling, which the organism does not control. The second loop does not
know *how* to stabilise the first. It only knows *that* the essential variables are out of bounds, and
it searches until they are back. Ashby called this **ultrastability**. It is the minimal formal model of
adaptation, and PoC C reproduces it, including its limit: blind search recovers often, not always.

### 4.2 Two-timescale meta-loops

The continuous version of the same structure is a slow loop that adapts the parameters of a fast one:

$$
\dot x = f(x, \theta), \qquad \dot \theta = \varepsilon\, g(x, \theta), \qquad 0 < \varepsilon \ll 1 .
$$

When $\varepsilon$ is small enough, singular perturbation theory justifies analysing the fast loop with
$\theta$ frozen, and the slow loop on the fast loop's equilibrium manifold [Khalil 2002]. When
$\varepsilon$ is too large, the timescales mix and the meta-loop can destabilise the loop it is meant to
improve. That is the **timescale separation rule**. PoC 2 (Section 7.2) shows a fast meta-loop losing
its regulated variable, and also that this does not always harm the task. Adaptive control (gain scheduling, model-reference adaptive control), learning-rate
control and hyperparameter optimisation are instances of this structure.

### 4.3 A ladder of loop orders

The same structure recurs across fields under different names:

| Order | What is regulated | Control theory | Organisations | Learning |
|---|---|---|---|---|
| 0 | nothing (open loop) | feedforward | fixed procedure | hard-coded rule |
| 1 | output toward a setpoint | PID, state feedback | single-loop learning | gradient step |
| 2 | the regulator's parameters or structure | adaptive control, ultrastability | double-loop learning | learning-rate control, meta-learning |
| 3 | goals, and how regulation itself is observed | supervisory control | Viable System Model System 5 | learning to choose objectives |

The organisational column follows Argyris and Schön's single- and double-loop learning [Argyris & Schön
1978], Bateson's levels of learning [Bateson 1972] and Beer's Viable System Model, a recursive
architecture of operations (System 1), coordination (2), control (3), intelligence (4) and policy (5),
in which every viable system contains and is contained in viable systems [Beer 1972]. Formally, each rung
adds a slower loop whose state is a parameter of the rung below, with timescale
$\varepsilon_1 \gg \varepsilon_2 \gg \varepsilon_3$.

### 4.4 Second-order cybernetics

Von Foerster's "cybernetics of cybernetics" puts the observer inside the system: describing, measuring
and regulating are themselves part of the loop [von Foerster 2003]. Maturana and Varela's *autopoiesis*
describes systems that continuously produce the components that produce them [Maturana & Varela 1980].
In engineering terms, second-order cybernetics brings two concerns:

1. **The sensor is part of the plant.** Once a measurement becomes a target, the regulated system adapts
   to the measurement. That is Goodhart's law in Strathern's formulation ("when a measure becomes a
   target, it ceases to be a good measure") [Strathern 1997, p. 308], and reward hacking in RL [Amodei et al.
   2016].
2. **Who regulates the regulator?** Every loop needs a monitor for its own health: saturated actuators,
   stale sensors, a disabled controller. Without one, the system fails silently.

## 5. Software: applied loops

Feedback control of computing systems is an established discipline [Hellerstein et al. 2004]. The table
summarises common software loops in cybernetic terms.

| Loop | Sensor | Setpoint | Actuator | Typical failure | Classic remedy |
|---|---|---|---|---|---|
| TCP congestion control | loss / delay | no congestion | window size | unfairness, collapse | AIMD [Jacobson 1988] |
| Horizontal autoscaler | CPU / queue / RPS | target utilisation | replica count | flapping | tolerance band, stabilisation window |
| Reconciliation controller | observed state | declared state | API calls | hot loops, fights between controllers | level-triggered design, single owner |
| Retry with backoff | errors / timeouts | success | retry timing | retry storms (positive feedback) | exponential backoff + jitter, budgets |
| Circuit breaker | error rate | healthy dependency | open / closed state | flapping | half-open probing, hysteresis |
| SRE error budget | SLI vs SLO | budget not exhausted | release velocity | ignored gate | policy with teeth [Beyer et al. 2016] |
| CI gate | test results | all green | merge allowed | flaky tests erode trust | quarantine, deflake loop |
| Agent budget governor | usage telemetry | allowance spent exactly at reset | concurrency, effort | limit hit mid-task | predictive cap + hard stops |

### 5.1 AIMD: fairness from one bit

Jacobson's congestion avoidance [Jacobson 1988] and Chiu and Jain's analysis [Chiu & Jain 1989] are
among the best-documented feedback designs in computing. Each flow sees only a binary signal
(overloaded or not) and updates its rate with

$$
x_i \leftarrow
\begin{cases}
x_i + a & \text{if } \sum_j x_j \le C,\\
b\,x_i & \text{otherwise,}
\end{cases}
\qquad a > 0,\; 0 < b < 1 .
$$

Additive increase moves every flow by the same amount, parallel to the fairness line. Multiplicative
decrease shrinks the flows proportionally, toward the origin, which reduces their absolute difference.
Repeated, the two moves converge to the fair and efficient point. Chiu and Jain show that a linear
control converges to efficiency and fairness, without central coordination and without truncation, only if
the decrease is multiplicative and the increase has an additive component, and that a purely additive increase converges
to fairness fastest. Fairness is measured with Jain's index
$J = (\sum x_i)^2 / (n \sum x_i^2) \in [1/n, 1]$. With synchronised losses, the aggregate oscillates
between $bC$ and $C$, so mean utilisation is about $(1 + b)/2$. PoC 3 reproduces this.

### 5.2 Autoscaling and reconciliation

The Kubernetes Horizontal Pod Autoscaler computes

$$
n_{\text{desired}} = \left\lceil n_{\text{current}} \cdot \frac{m_{\text{current}}}{m_{\text{target}}} \right\rceil ,
$$

a multiplicative proportional law. It is protected by a tolerance band, within which nothing is done,
and a scale-down stabilisation window [Kubernetes docs, HPA]. Both are standard anti-flapping devices:
the tolerance band is a dead zone and the stabilisation window is a rate limit on the actuator, needed
because pod start-up and metric scraping add dead time (Section 3.2). More generally, Kubernetes
controllers are **reconciliation loops**: they compare the desired state with the observed state and act
to converge them. Because all action is based on observation rather than on a state diagram, a controller
that fails or restarts simply picks up where it left off [Burns et al. 2016]. The same property, often
called level-triggered design (reacting to the current difference rather than to individual change
events), lets the loop heal missed events on the next pass. This is the canonical loop of Section 2, applied to
infrastructure.

### 5.3 Metastable failures: positive feedback in production

Bronson et al. describe *metastable failures*: a trigger such as a load spike or a cache flush pushes a
system into a bad state that persists after the trigger is gone, because a positive feedback loop
sustains it [Bronson et al. 2021]. Typical loops: timeouts cause retries, retries add load, load causes
more timeouts. In control terms, a second, unstable equilibrium coexists with the healthy one, and the
trigger moves the system across the separatrix. The remedies all **cut the gain of the positive loop**:
retry budgets, jittered exponential backoff, load shedding, admission control. Adding capacity helps only
if it moves the system back across the separatrix.

### 5.4 Error budgets as integral control

An SLO of 99.9 % defines an error budget of 0.1 % of requests per window. Spending it is an
*integral* of errors over time, and the policy "freeze risky releases when the budget is exhausted" is
an integral controller acting on release velocity. The SRE book itself calls this "control loop" the way
to manage release velocity and halts releases when the budget is spent [Beyer et al. 2016, ch. 3]. Like any integral controller it
removes steady-state error, here a chronic reliability shortfall, and like any integral controller it
can wind up: a budget blown by one incident should not freeze releases for a whole quarter. Burn-rate
alerts add derivative-like action, reacting to the slope rather than the accumulated sum.

### 5.5 Agent loops: a self-referential case study

The system that wrote this draft is itself a stack of feedback loops, which makes it a convenient worked
example.

- **First-order loop (task).** An LLM agent runs observe, act, check. Each tool result is a sensor
  reading. Tests and assertions are comparators. In the related notes in this repository, assertion-driven
  architectures and recursive agent loops address exactly this level (see
  [`../../notes/ada-control-pattern-for-llm-ops-agents.md`](../../notes/ada-control-pattern-for-llm-ops-agents.md),
  [`../../notes/infinite-ai-agent-loops.md`](../../notes/infinite-ai-agent-loops.md),
  [`../../notes/mra-4-reference-architecture.md`](../../notes/mra-4-reference-architecture.md)).
- **Second-order loop (budget governor).** The operator's budget-planner tool regulates *how many
  agents run and at what effort* from measured usage. Its setpoint is "the weekly allowance is spent
  almost exactly at reset", since allowance left at reset is wasted and running out mid-task crashes the
  work. With $u_7$ and $u_5$ the 7-day and 5-hour usage fractions and $T$ the hours until the weekly
  reset, the rule computes a pace ratio and a concurrency cap:

  $$
  P = \frac{1 - u_7}{0.2\, T / 5}, \qquad I = \frac{P}{0.5}, \qquad
  N = \min\!\left(\lceil 8 I \rceil,\; \left\lfloor \frac{0.89 - u_5}{c \cdot \min(15, t_5)} \right\rfloor\right),
  $$

  where $c$ is a calibrated per-agent burn rate per minute and $t_5$ the minutes left in the 5-hour
  window. The first term is a proportional law on the pace error. The second is a *predictive*
  constraint: it caps $N$ so that the projected burn until the next checkpoint cannot cross the 89 %
  safety line. On top sit bang-bang hard stops: no new agents at $u_5 \ge 0.8$, pause at about $0.89$,
  no new agents at $u_7 \ge 0.9$. The layering is the textbook one: proportional control for efficiency, model
  predictive constraints for safety, and a discrete supervisor for emergencies. The constants are
  re-calibrated when measured burn disagrees, which makes the calibration itself a slow third loop.

  **The efficiency layer does not reach its setpoint.** In a closed-loop simulation with the default constants and
  work always waiting, 90 % of the weekly allowance is gone after 26 hours instead of seven days
  ([loop card](../../loops/budget-planner.md)). The cause is the actuator, not the gain: the proportional term never
  goes below one agent, and one agent working without a break already burns about nine times the rate that would last
  the week. Below that floor the law saturates, and only the hard stops still act. Real workers wait and finish, so
  26 hours is an upper bound on the speed, not a forecast. The lesson is general: check that the smallest step of the
  actuator is finer than the correction the loop needs. If it is not, regulate another variable, here *when* agents run
  (duty) instead of how many.

  **A finer actuator is not enough.** A later [pace regulator](../../loops/pace-regulator.md) can switch all workers off
  and steers by the measured burn. In the same simulation 90 % of the allowance is then gone after 75 hours instead of 26,
  still far from the week. Changing one thing at a time shows three causes. The smallest is a guard against oscillation: after three reversals in a 5-hour window the level
  freezes, sometimes with the worker on; without the freeze it is 85 hours. The second is the restart: every window
  begins with one worker for half an hour, and a window that starts with no worker gives 116 hours. The largest cause is the setpoint. The target for
  the window is computed from the current usage, so every overspend raises it, and the error that should call for a longer
  pause disappears. With one fixed target per window, the even share of what was left at its start, it is 150 hours, close to the 151 of an even pace.
  That variant is tested in simulation only, and at twice the burn it falls short too: there the restart matters most. The lesson: a
  setpoint that is recomputed from the measured state must not absorb the error.
- **Third-order loop (board).** Tasks, questions and logs on a shared task board let the human set
  goals and correct the agents' direction. That is the System 5 of the arrangement.

The cybernetic lens predicts this stack's failure modes: a stale usage reading (dead time), several
workers sharing one budget (coupled loops that each assume they own the actuator), and a governor
without its own health monitor. All of these are on the review list for Section 9.

## 6. Machine learning: optimisers as regulators

### 6.1 Gradient descent is a feedback loop

Gradient descent $\theta_{k+1} = \theta_k - \eta \nabla \mathcal{L}(\theta_k)$ drives the error signal
$\nabla \mathcal{L}$ to zero. Near a minimum $\theta^*$ with Hessian $H$, the error
$e_k = \theta_k - \theta^*$ evolves linearly:

$$
e_{k+1} = (I - \eta H)\, e_k, \qquad \text{stable} \iff 0 < \eta < \frac{2}{\lambda_{\max}(H)} . \qquad (3)
$$

The learning rate is the **loop gain**. Too low gives slow convergence and too high gives oscillation and
divergence along the stiffest direction. The condition number $\lambda_{\max}/\lambda_{\min}$ bounds the
convergence rate any single fixed gain can achieve. Treating optimisation algorithms as feedback
interconnections allows robust-control tools to certify their convergence rates [Lessard et al. 2016].

Momentum makes the analogy literal. The heavy-ball update
$\theta_{k+1} = \theta_k - \eta \nabla \mathcal{L}(\theta_k) + \beta (\theta_k - \theta_{k-1})$
[Polyak 1964] accumulates past gradients like an integral term. An et al. read SGD with momentum as PI
control and added a derivative term to reduce overshoot [An et al. 2018]. Adam's per-coordinate
normalisation by a running second-moment estimate [Kingma & Ba 2015] is a form of **gain scheduling**.

### 6.2 Learning-rate control is the second-order loop

Since the gain must match the curvature, and the curvature is unknown and changes, a second loop can tune
the gain online. Hypergradient descent [Baydin et al. 2018] differentiates the loss with respect to the
learning rate and descends on it:

$$
\eta_t = \eta_{t-1} + \beta\, \nabla \mathcal{L}(\theta_{t-1}) \cdot \nabla \mathcal{L}(\theta_{t-2}) .
$$

The sensor is the alignment of consecutive gradients. If they agree, the step was too timid, so the gain
goes up. If they point in opposite directions, the iterate jumped across a valley, so the gain goes down.
PoC 2 uses a scale-free, cosine-normalised multiplicative form,
$\eta_t = \eta_{t-1}\,(1 + \beta \cos(g_{t-1}, g_{t-2}))$, which avoids matching $\beta$ to the gradient
magnitude. An older relative, the "bold driver" heuristic, steers on the loss itself: grow $\eta$ a
little after every improvement, cut it sharply and reject the step after every deterioration [Battiti
1989]. Like AIMD in Section 5.1 it probes gently and retreats sharply, but it is not AIMD: both moves are
multiplicative (Battiti suggests factors of about 1.1 up and 0.5 down).
Plateau-based schedulers are dead-zone controllers of the same family.

The PoC result is the interesting part. **Without any curvature information, both controllers drive the
learning rate to within 10 % of the stability edge $2/\lambda_{\max}(H^*)$ of Eq. (3) and hold it
there.** This is a mirror image of the "edge of stability" observed in neural network training. With a
fixed $\eta$, the sharpness $\lambda_{\max}$ of the loss rises until it hovers near $2/\eta$ [Cohen et al.
2021], an implicit self-stabilisation of gradient descent [Damian et al. 2023]. In both cases the coupled
system organises itself at the boundary of the first loop's stability region. In our case the gain moves
to meet the curvature. In theirs the curvature moves to meet the gain.

### 6.3 Reinforcement learning and the model inside the regulator

Reinforcement learning is cybernetics with a learned controller: agent and environment form a closed
loop [Sutton & Barto 2018, ch. 3]. The reward is not itself an error signal: it evaluates the action taken
and does not say which action was correct [Sutton & Barto 2018, ch. 2]. The error that drives learning is
the TD error, computed from reward and value estimates [Sutton & Barto 2018, p. 121]. TD learning is a Robbins–Monro iteration
(Section 2.5). Actor–critic methods pair a controller (actor) with a value model (critic), a concrete
instance of the good regulator theorem (Section 3.4). Reward hacking is the second-order problem of
Section 4.4: the agent regulates the measurement, not the intent [Amodei et al. 2016, Section 4].

### 6.4 Positive feedback: model collapse

When models are trained on data produced by earlier models, the training distribution becomes a function
of the model. That closes a loop through the world. Shumailov et al. show that, iterated, this loop
loses the tails of the original distribution and degrades models [Shumailov et al. 2024]. A one-line
illustration (ours, not from that paper): fit a Gaussian by maximum likelihood to $n$ samples drawn from
the previous generation's fit. Since $\mathbb{E}[\hat\sigma^2] = \frac{n-1}{n}\sigma^2$,

$$
\mathbb{E}\big[\sigma_t^2\big] = \left(\frac{n-1}{n}\right)^{t} \sigma_0^2 \;\longrightarrow\; 0 ,
$$

so the expected variance decays geometrically. Without fresh data from outside the loop the system
forgets its own diversity. The cybernetic remedy is to keep an external reference in the loop: retain
real data and anchor each generation to it.

## 7. Proofs of concept

The scripts import their algorithms from the `cybernetics` package of this repository (`algorithms/`, numpy only; matplotlib for plots), use fixed seeds, write their metrics to
`results/*.json` and exit non-zero if any claimed behaviour is not observed. `make poc` runs them; all
40 checks pass at the time of writing.

### 7.1 PoC 1: first- and second-order loops (`poc/control_loops.py`, 15 checks)

**A. P, PI and PID.** The plant is two lags ($\tau = 5$ s, $\tau_2 = 1$ s, DC gain $K = 2$), with
actuator saturation $|u| \le 5$, measurement noise and a load disturbance $d = -0.5$ at $t = 30$ s. All
loops use $K_p = 2$. PI adds $K_i = 0.5$ and PID adds $K_d = 1$ with a filtered derivative on the
measurement and conditional-integration anti-windup.

| Controller | Overshoot | 2 % settling | $e_{ss}$ before disturbance | $e_{ss}$ after disturbance |
|---|---|---|---|---|
| P | 0 % | never (offset) | 0.2001 (theory 0.2) | 0.4002 (theory 0.4) |
| PI | 17.26 % | 7.0 s | 0.0000 | 0.0005 |
| PID | 12.67 % | 11.45 s | 0.0000 | 0.0003 |

The P loop matches Eq. (1) to within $2 \times 10^{-4}$, both before and after the disturbance. Integral
action removes the offset down to the noise level, as the internal model principle predicts. With the
same $K_p, K_i$, the D term cut overshoot from 17.3 % to 12.7 % but lengthened 2 % settling from 7.0 s to
11.5 s. Here the derivative trades speed for damping, a reminder that "add D" is not free.

![P/PI/PID responses with a load disturbance at $t = 30$ s.](figures/fig1-pid.png){width=90%}

**B. Dead time caps the gain.** For $\tau = 5$ s, $K = 2$ and a dead time $L = 1$ s, Eq. (2) gives
$\omega_u = 1.6887$ rad/s (period 3.72 s) and $K_{p,u} = 4.2512$. Simulated at $0.9 K_{p,u}$, the
oscillation envelope shrinks by a factor of 19 (ratio 0.052 between the last and second quarters of the
run). At $1.1 K_{p,u}$ it grows by a factor of 9.3. Without the delay the same plant is stable for every
positive gain.

![P control with 1 s dead time just below and just above the critical gain.](figures/fig2-dead-time.png){width=90%}

**C. Ashby's homeostat.** Four units follow $\dot x = (W + E - 0.6 I)\, x + \text{noise}$, with
essential-variable bounds $|x_i| \le 1$. The ultrastable variant re-draws row $i$ of $W$ uniformly in
$[-1, 1]$ whenever $|x_i|$ leaves its bounds (refractory time 2). Both variants start from the same
stable $W$. At $t = 100$ and $t = 200$ the environment $E$ changes to a configuration that destabilises
the current one.

| Epoch | Ultrastable: uniselector steps | Time to last step | Final $\max \operatorname{Re} \lambda$ | Single loop: final $\max \operatorname{Re} \lambda$ | Single loop in bounds? |
|---|---|---|---|---|---|
| 0–100 | 0 | — | $-0.225$ | $-0.225$ | yes |
| 100–200 | 3 | 11.05 | $-0.251$ | $+0.498$ | no |
| 200–300 | 1 | 53.45 | $-0.338$ | $+0.269$ | no |

The double-loop system re-stabilises after each change with a handful of blind random steps (4 in
total). The single-loop system, which lacks only the second loop, leaves its bounds and stays out.
(Strictly, after $t = 100$ the two variants face different environments, because each change is drawn
until it breaks *that variant's* current configuration, and their noise streams diverge. The comparison
is between architectures, not a paired trial.)
The second loop needs no model of *how* to stabilise. It needs only a reliable signal *that* the
essential variables are out of bounds, plus enough variety in its search space, which is requisite
variety again. The slow recovery in the third epoch (53 s) comes from a weakly unstable mode
($\max\operatorname{Re}\lambda = 0.072$ five seconds after the change) that takes time to reach the bound: a weak alarm signal
gives a late reaction.

**One seed is not a success rate.** The table shows one run (seed 7), and that run is one of the successful half. Over
200 seeds (`poc/homeostat_robustness.py`) the second loop left the system stable at the end of the epoch
after 73.5 % of the first changes and 71 % of the second ones, and after both in 50.5 % of the runs. The single
loop never became stable again, which follows from its construction. In 16 % of the ultrastable runs the variables were in bounds at
the end of an epoch although the matrix was unstable: the alarm had not fired yet. So the architecture is what
makes recovery possible, while speed and reliability depend on the search space, the refractory time and the time available.


![Homeostat: ultrastable (left) vs single loop (right). Dashed lines mark environment changes; red lines mark uniselector steps.](figures/fig3-homeostat.png){width=100%}

### 7.2 PoC 2: the learning rate as a regulated variable (`poc/adaptive_lr.py`, 12 checks; `poc/lr_seed_sweep.py`, 6 checks)

Full-batch gradient descent on L2-regularised logistic regression with $n = 2000$ samples and $d = 10$
features scaled from 1 to 10, and noisy labels. The Hessian at the optimum has condition number 163.7,
$\lambda_{\max}(H^*) = 9.013$, so the local stability edge is $2/\lambda_{\max} = 0.2219$. The usual
safe step $1/L$ uses a global smoothness bound $L = 25.25$ and is therefore about 5.6 times below that
edge. The optimum is found by Newton's method. The target is a loss gap of $10^{-6}$ within 3000
iterations. Two fixed baselines bracket the controllers: the textbook safe step $1/L$, and an *oracle*
step $2/(\lambda_{\max} + \lambda_{\min})$ computed from the Hessian at the optimum, which is optimal for
a quadratic and not available in practice. Both controllers start from a deliberately poor gain, 20
times below $1/L$: $\eta_0 = 0.05/L = 0.00198$.

| Rule | $\eta_0$ | Iterations to gap $\le 10^{-6}$ | Final gap | Median $\eta$ over the last 200 iterations, relative to $2/\lambda_{\max}$ |
|---|---|---|---|---|
| fixed-small ($0.05/L$) | 0.00198 | not reached | $3.4 \times 10^{-2}$ | 0.009 |
| fixed-1/L (textbook safe step) | 0.0396 | 2331 | $5.4 \times 10^{-8}$ | 0.178 |
| oracle $2/(\lambda_{\max}+\lambda_{\min})$ (needs $H^*$) | 0.2206 | 529 | $9.8 \times 10^{-14}$ | 0.994 |
| fixed-large ($2.5/\lambda_{\max}$) | 0.277 | not reached (oscillates) | $8.5 \times 10^{-2}$ | 1.25 |
| hypergradient, $\beta = 0.01$ (slow outer loop) | 0.00198 | **883** | $9.8 \times 10^{-14}$ | **0.975** |
| hypergradient, $\beta = 0.1$ (fast outer loop) | 0.00198 | not reached (limit cycle) | $2.3 \times 10^{-4}$ | 1.166 |
| bold driver (×1.1 up, ×0.5 down + reject) | 0.00198 | **471** | $9.8 \times 10^{-14}$ | **1.077** |

(Bold-driver iterations include rejected steps, and each one costs a loss and gradient evaluation.)
Three findings:

1. **The gain finds the edge on its own.** Both well-behaved controllers raise the gain by more than 100
   times and settle within 10 % of $2/\lambda_{\max}(H^*)$, a quantity neither of them computes. The
   stability edge is not a hazard to avoid but an attractor that a simple feedback law locates
   (Section 6.2).
2. **A fast outer loop loses the gain, and here also the target.** The *same* hypergradient controller with a ten
   times larger $\beta = 0.1$ overshoots to 4.8 times the edge, then falls into a limit cycle and stalls
   at a gap of $2.3 \times 10^{-4}$. That is the failure Section 4.2 warns of. The seed sweep below shows how far it
   generalises.
3. **Close to the oracle without curvature information.** The textbook safe step $1/L$ needs 2331
   iterations and the oracle step needs 529. Starting 20 times below $1/L$, the slow hypergradient
   controller needs 883 iterations (2.6 times fewer than $1/L$, 1.7 times the oracle). Bold driver needs
   471 (4.9 times fewer than $1/L$, slightly fewer than the oracle, rejected steps included). The fixed
   rate set just beyond the edge never converges. This is one deterministic, convex problem. Section 9
   lists the stochastic follow-up.

**One problem is not a rule.** Over 200 random problems of the same kind (`poc/lr_seed_sweep.py`; same start and
budget of 3000 iterations):

<!-- table:lr-sweep -->
| Rule | Missed the target | Median iterations when reached | Late $\eta$ within 10 % of the edge | Median peak $\eta$ / edge |
| --- | --- | --- | --- | --- |
| hypergradient, $\beta = 0.003$ | 0 % | 1434 | 99.5 % | 1.3 |
| hypergradient, $\beta = 0.01$ | 0 % | 775 | 100 % | 1.8 |
| hypergradient, $\beta = 0.03$ | 2 % | 470 | 98.5 % | 2.7 |
| hypergradient, $\beta = 0.1$ | 63.5 % | 369 | 13 % | 5.1 |
| hypergradient, $\beta = 0.3$ | 1 % | 181 | 0 % | 5.7 |
| bold driver | 0 % | 303 | 100 % | 5.4 |
<!-- /table -->

What holds on nearly all of them is the *regulation*: the slow controllers ($\beta \le 0.03$) and the bold driver end within 10 % of the
edge, the fast ones ($\beta \ge 0.1$) rarely or never do. What does not follow is that a faster outer loop spoils the *task*.
$\beta = 0.1$ misses the target on most problems, but $\beta = 0.3$ misses it on very few and, when it gets there, needs the
fewest iterations of all. Its gain keeps swinging around the edge, and gradient descent converges anyway; we have not analysed
why. The seed 3 above is therefore a typical case for $\beta = 0.1$, not evidence for a general threshold. $\beta$ is
also a gain, not a measured ratio of timescales.

![Loss gap (left) and learning-rate trajectories (right); the dashed red line marks the stability edge of Eq. (3).](figures/fig4-adaptive-lr.png){width=100%}

### 7.3 PoC 3: AIMD fairness (`poc/aimd_fairness.py`, 4 checks)

Two flows share capacity $C = 100$ and start at rates $(80, 5)$ (Jain index 0.562). Increase is $+1$ or
$\times 1.05$, decrease is $\times 0.5$ or $-2$. Averages are over the last 200 of 600 steps.

| Law | Jain index | Mean utilisation | Final rate ratio |
|---|---|---|---|
| AIMD | **1.000** | 0.745 (theory $(1+b)/2 = 0.75$) | 1.0 |
| AIAD | 0.635 | 0.990 | 6.8 |
| MIMD | 0.562 (unchanged) | 0.738 | 16.0 (unchanged) |
| MIAD | 0.500 (one flow starved) | 1.015 (overloaded) | $\approx 10^{11}$ |

Only AIMD reaches the fair point, at the predicted utilisation. MIMD preserves the initial ratio exactly
(16:1), so it stays exactly as unfair as it started. MIAD hands the whole link to one flow and keeps it
overloaded. A single bit of shared feedback and the right asymmetry of gains are enough for distributed
fairness, with no communication between the flows.

![Chiu–Jain phase plot: trajectories of the four linear laws.](figures/fig5-aimd.png){width=70%}

## 8. Design rules

The theory and the PoCs condense into a checklist for anyone building a self-regulating system:

1. **Name the loop.** For each regulated quantity, write down sensor, setpoint, comparator, actuator,
   disturbance and *loop delay*. Unnamed loops still exist; they are just untuned.
2. **Respect the dead-time ceiling.** Gain must fall as delay grows (Eq. 2). Speed up the sensor before
   making the controller more aggressive.
3. **Integrate to remove offsets, and bound the integrator.** Use integral action where chronic error
   matters, with anti-windup wherever the actuator saturates (budgets, quotas, replica limits).
4. **Separate timescales.** Start with a meta-loop clearly slower than the loop it tunes, and speed it up only against
   a measurement. "Ten times slower" is a rule of thumb, not a result of this paper: in PoC 2 slow controllers hold the
   gain near the edge and fast ones do not, but the damage to the task is not monotonic (Section 7.2). For linear cascades the
   limit can be computed ([`hierarchy.py`](../../algorithms/cybernetics/hierarchy.py)).
5. **Match variety.** The regulator's repertoire must cover the disturbance repertoire (Section 3.3).
   When it cannot, add a second-order loop that changes the repertoire (Section 4.1).
6. **Hunt for positive loops.** Retries, caches, recommendation feedback and synthetic training data
   create amplifying loops. Find them, cap their gain and keep an external reference in the loop
   (Sections 5.3 and 6.4).
7. **Guard the sensor.** If the measurement is the target, the system will optimise the measurement.
   Use several partly independent signals and keep the essential variables themselves observable
   (Section 4.4).
8. **Monitor the regulator.** Every controller needs a health signal: actuator saturation, stale input,
   oscillation detection. A silent regulator is worse than none, because people trust it.
9. **Layer controls.** Use smooth control for efficiency, predictive constraints for safety and discrete
   hard stops for emergencies (Section 5.5). Each layer should be simple enough to reason about.
10. **Prefer level-triggered loops.** Reconcile toward the declared state instead of reacting to edges,
    so that missed events heal themselves (Section 5.2).

## 9. Open questions and next steps

- **A unified "loop order" calculus.** Section 4.3 is a table, not a theory. Can stability of an
  $n$-level hierarchy be certified compositionally, for example with nested singular perturbation bounds
  or small-gain arguments per level? For linear sampled cascades the module
  [`hierarchy.py`](../../algorithms/cybernetics/hierarchy.py) has an exact stability check and small-gain
  tests; nonlinear loops remain open.
- **Stochastic version of PoC 2.** Do hypergradient and bold-driver controllers still locate the
  (noisier) edge with mini-batch gradients? How does the result relate to the edge-of-stability dynamics
  of neural networks?
- **A homeostat for agents.** Implement ultrastability for LLM agents: essential variables (budget,
  error rate, test status), bounds, and a random or structured re-configuration step (prompt, tool set,
  model, effort) when they are violated. Compare it with hand-written retry logic.
- **Coupled workers under the budget governor.** The simulation behind Section 5.5 treats the pool as one identical load.
  Model several different workers sharing one budget, which makes it a coupled multi-agent loop. Check for
  oscillation and for unfair starvation between workers, an AIMD-style question.
- **Requisite variety in software testing.** Can the entropy form of Ashby's law give a useful lower
  bound on test-suite size or assertion diversity for a given fault model?

## 10. Status of this draft

- **Done:** outline, core theory (Sections 2–4), software and ML mappings (Sections 5–6), three runnable
  PoCs (plus two 200-seed studies) with 40 automated checks and five figures (Section 7), design rules (Section 8).
- **References:** all 35 were checked on 2026-12-26. Authors, title, venue, year, volume and pages come
  from Crossref, DataCite, arXiv or the publisher, and for books without a DOI from library catalogues or
  published reviews. Smith 1957 was confirmed only through later papers that cite it. The full text was
  opened for three: Battiti 1989, Chiu & Jain 1989 (one claim corrected for each) and Strathern 1997
  (quotation confirmed).
- **Claim-by-claim check (2026-12-26, second pass):** every citing sentence was compared with the source.
  Full text opened: Ashby 1956 (variety bound and its assumptions, S.11/7–11/8, now stated), Bronson et
  al. 2021, Burns et al. 2016 (level-triggered wording is not from that paper, now separated), Baydin et
  al. 2018 (update rule), Cohen et al. 2021, Jacobson 1988 (AIMD), the Kubernetes HPA page (formula,
  0.1 tolerance, scale-down window) and SRE ch. 3 (budget halts releases, called a "control loop" there).
  Abstract only: An et al. 2018, Shumailov et al. 2024.
- **Page-level check (2026-12-28, third pass):** openly available texts were searched for the passage
  behind each claim. Confirmed: Wiener 1948 (2019 reissue), Ashby 1952 (1954 printing), Bode 1945, Åström
  & Murray 2008, Sutton & Barto 2018, Conant & Ashby 1970, Kalman 1960 (a retyped copy, hence no page
  number), Amodei et al., Kingma & Ba (moment estimates only; "gain scheduling" is our reading), Lessard
  et al. and Damian et al. Three claims were corrected: Bode's theorem does not cover unstable plants, the
  homeostat's bounded quantity is a main variable, and Sutton & Barto do not call the reward an error
  signal.
- **Not opened (no open full text reached):** Khalil, Francis & Wonham, Robbins & Monro, Smith, Polyak,
  Argyris & Schön, Bateson, Beer, von Foerster 2003, Maturana & Varela and Hellerstein et al. These are
  still cited for their standard, widely restated results, without page numbers.
- **Missing before publication:** page-level confirmation of the eleven sources not opened; a related-work section on modern adaptive control and safe RL; a stochastic PoC 2; proofreading
  by a human; a decision on venue and visibility (Sernik's call); a decision on whether Section 5.5 stays,
  since it reproduces formulas from private tooling and configuration. The PDF could not be built on the
  authoring host, which has no LaTeX distribution. The `.tex` is generated by pandoc and should compile
  with `make pdf` wherever LaTeX is installed. This is untested.

## References

*Bibliographic data checked on 2026-12-26 (Section 10). Page counts refer to the edition cited.*

- [Amodei et al. 2016] D. Amodei, C. Olah, J. Steinhardt, P. Christiano, J. Schulman, D. Mané. *Concrete
  Problems in AI Safety.* arXiv preprint, 2016. [arXiv:1606.06565](https://arxiv.org/abs/1606.06565).
- [An et al. 2018] W. An, H. Wang, Q. Sun, J. Xu, Q. Dai, L. Zhang. *A PID Controller Approach for
  Stochastic Optimization of Deep Networks.* IEEE/CVF Conference on Computer Vision and Pattern
  Recognition (CVPR), 2018, pp. 8522–8531.
  [doi:10.1109/CVPR.2018.00889](https://doi.org/10.1109/CVPR.2018.00889).
- [Argyris & Schön 1978] C. Argyris, D. A. Schön. *Organizational Learning: A Theory of Action
  Perspective.* Addison-Wesley, 1978, 344 pp. ISBN 0-201-00174-8.
- [Ashby 1952] W. R. Ashby. *Design for a Brain.* Chapman & Hall, 1952, ix + 260 pp. Scan of the 1954
  Wiley printing: [doi:10.5962/bhl.title.6969](https://doi.org/10.5962/bhl.title.6969).
- [Ashby 1956] W. R. Ashby. *An Introduction to Cybernetics.* Chapman & Hall, 1956, 295 pp. Scan of the
  1956 Wiley printing: [doi:10.5962/bhl.title.5851](https://doi.org/10.5962/bhl.title.5851).
- [Åström & Murray 2008] K. J. Åström, R. M. Murray. *Feedback Systems: An Introduction for Scientists
  and Engineers.* Princeton University Press, 2008.
  [doi:10.1515/9781400828739](https://doi.org/10.1515/9781400828739). 2nd ed. 2021, ISBN
  978-0-691-21347-7.
- [Bateson 1972] G. Bateson. *Steps to an Ecology of Mind.* Chandler, 1972. ISBN 0-8102-0447-9.
- [Battiti 1989] R. Battiti. *Accelerated Backpropagation Learning: Two Optimization Methods.* Complex
  Systems 3(4), 1989, pp. 331–342. [Publisher
  PDF](https://content.wolfram.com/sites/13/2018/02/03-4-2.pdf) (no DOI).
- [Baydin et al. 2018] A. G. Baydin, R. Cornish, D. Martínez Rubio, M. Schmidt, F. Wood. *Online
  Learning Rate Adaptation with Hypergradient Descent.* ICLR, 2018.
  [arXiv:1703.04782](https://arxiv.org/abs/1703.04782).
- [Beer 1972] S. Beer. *Brain of the Firm.* Allen Lane The Penguin Press, 1972, 319 pp. ISBN
  0-7139-0219-1.
- [Beyer et al. 2016] B. Beyer, C. Jones, J. Petoff, N. R. Murphy (eds.). *Site Reliability Engineering:
  How Google Runs Production Systems.* O'Reilly, 2016. ISBN 978-1-4919-2912-4. Error budgets: ch. 3, [*Embracing Risk*](https://sre.google/sre-book/embracing-risk/).
- [Bode 1945] H. W. Bode. *Network Analysis and Feedback Amplifier Design.* Van Nostrand, 1945, xii +
  551 pp.
- [Bronson et al. 2021] N. Bronson, A. Aghayev, A. Charapko, T. Zhu. *Metastable Failures in Distributed
  Systems.* Workshop on Hot Topics in Operating Systems (HotOS '21), 2021, pp. 221–227.
  [doi:10.1145/3458336.3465286](https://doi.org/10.1145/3458336.3465286).
- [Burns et al. 2016] B. Burns, B. Grant, D. Oppenheimer, E. Brewer, J. Wilkes. *Borg, Omega, and
  Kubernetes.* ACM Queue 14(1), 2016, pp. 70–93.
  [doi:10.1145/2898442.2898444](https://doi.org/10.1145/2898442.2898444).
- [Chiu & Jain 1989] D.-M. Chiu, R. Jain. *Analysis of the Increase and Decrease Algorithms for
  Congestion Avoidance in Computer Networks.* Computer Networks and ISDN Systems 17(1), 1989, pp. 1–14.
  [doi:10.1016/0169-7552(89)90019-6](https://doi.org/10.1016/0169-7552(89)90019-6).
- [Cohen et al. 2021] J. M. Cohen, S. Kaur, Y. Li, J. Z. Kolter, A. Talwalkar. *Gradient Descent on
  Neural Networks Typically Occurs at the Edge of Stability.* ICLR, 2021.
  [arXiv:2103.00065](https://arxiv.org/abs/2103.00065).
- [Conant & Ashby 1970] R. C. Conant, W. R. Ashby. *Every Good Regulator of a System Must Be a Model of
  That System.* International Journal of Systems Science 1(2), 1970, pp. 89–97.
  [doi:10.1080/00207727008920220](https://doi.org/10.1080/00207727008920220).
- [Damian et al. 2023] A. Damian, E. Nichani, J. D. Lee. *Self-Stabilization: The Implicit Bias of
  Gradient Descent at the Edge of Stability.* ICLR, 2023.
  [arXiv:2209.15594](https://arxiv.org/abs/2209.15594).
- [Francis & Wonham 1976] B. A. Francis, W. M. Wonham. *The Internal Model Principle of Control Theory.*
  Automatica 12(5), 1976, pp. 457–465.
  [doi:10.1016/0005-1098(76)90006-6](https://doi.org/10.1016/0005-1098(76)90006-6).
- [Hellerstein et al. 2004] J. L. Hellerstein, Y. Diao, S. Parekh, D. M. Tilbury. *Feedback Control of
  Computing Systems.* Wiley-IEEE Press, 2004.
  [doi:10.1002/047166880X](https://doi.org/10.1002/047166880X).
- [Jacobson 1988] V. Jacobson. *Congestion Avoidance and Control.* ACM SIGCOMM '88, 1988, pp. 314–329.
  [doi:10.1145/52324.52356](https://doi.org/10.1145/52324.52356).
- [Kalman 1960] R. E. Kalman. *A New Approach to Linear Filtering and Prediction Problems.* Journal of
  Basic Engineering 82(1), 1960, pp. 35–45. [doi:10.1115/1.3662552](https://doi.org/10.1115/1.3662552).
- [Khalil 2002] H. K. Khalil. *Nonlinear Systems* (3rd ed.). Prentice Hall, 2002, xv + 750 pp. ISBN
  0-13-067389-7.
- [Kingma & Ba 2015] D. P. Kingma, J. Ba. *Adam: A Method for Stochastic Optimization.* ICLR, 2015.
  [arXiv:1412.6980](https://arxiv.org/abs/1412.6980).
- [Kubernetes docs, HPA] The Kubernetes Authors. *Horizontal Pod Autoscaling* (official documentation,
  section "Algorithm details").
  <https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/>, accessed
  2026-12-26.
- [Lessard et al. 2016] L. Lessard, B. Recht, A. Packard. *Analysis and Design of Optimization
  Algorithms via Integral Quadratic Constraints.* SIAM Journal on Optimization 26(1), 2016, pp. 57–95.
  [doi:10.1137/15M1009597](https://doi.org/10.1137/15M1009597).
- [Maturana & Varela 1980] H. R. Maturana, F. J. Varela. *Autopoiesis and Cognition: The Realization of
  the Living.* Reidel, 1980. [doi:10.1007/978-94-009-8947-4](https://doi.org/10.1007/978-94-009-8947-4).
- [Polyak 1964] B. T. Polyak. *Some Methods of Speeding Up the Convergence of Iteration Methods.* USSR
  Computational Mathematics and Mathematical Physics 4(5), 1964, pp. 1–17.
  [doi:10.1016/0041-5553(64)90137-5](https://doi.org/10.1016/0041-5553(64)90137-5).
- [Robbins & Monro 1951] H. Robbins, S. Monro. *A Stochastic Approximation Method.* Annals of
  Mathematical Statistics 22(3), 1951, pp. 400–407.
  [doi:10.1214/aoms/1177729586](https://doi.org/10.1214/aoms/1177729586).
- [Shumailov et al. 2024] I. Shumailov, Z. Shumaylov, Y. Zhao, N. Papernot, R. Anderson, Y. Gal. *AI
  Models Collapse When Trained on Recursively Generated Data.* Nature 631, 2024, pp. 755–759.
  [doi:10.1038/s41586-024-07566-y](https://doi.org/10.1038/s41586-024-07566-y).
- [Smith 1957] O. J. M. Smith. *Closer Control of Loops with Dead Time.* Chemical Engineering Progress
  53(5), 1957, pp. 217–219 (no DOI).
- [Strathern 1997] M. Strathern. *"Improving Ratings": Audit in the British University System.* European
  Review 5(3), 1997, pp. 305–321.
  [doi:10.1017/S1062798700002660](https://doi.org/10.1017/S1062798700002660).
- [Sutton & Barto 2018] R. S. Sutton, A. G. Barto. *Reinforcement Learning: An Introduction* (2nd ed.).
  MIT Press, 2018, xxii + 526 pp. ISBN 978-0-262-03924-6.
- [von Foerster 2003] H. von Foerster. *Understanding Understanding: Essays on Cybernetics and
  Cognition.* Springer, 2003. [doi:10.1007/b97451](https://doi.org/10.1007/b97451).
- [Wiener 1948] N. Wiener. *Cybernetics: Or Control and Communication in the Animal and the Machine.*
  The Technology Press / Wiley / Hermann, 1948, 194 pp. MIT Press reissue, 2019:
  [doi:10.7551/mitpress/11810.001.0001](https://doi.org/10.7551/mitpress/11810.001.0001).
