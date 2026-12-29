# The Final Equation: consolidated statement (v12.0)

One place for the latest version of the framework: what it says, what each symbol means, how it is derived, what it assumes, a solved numeric example, what changed from v5 to v12, and what is still open. The [v12.0 catalogue](final-equation-v12.html) stays the source; equation numbers are its numbers.

**Result in short**

- The latest printed objective is Eq. 203 (v12.0). It cannot be optimised as printed: its constraints contradict each other, and most terms added since v8.0 are constants, sets or uncomputable (section 2).
- The part that can be computed is the v7.0 objective, Eq. 112, with its constraints, Eq. 113. It needs seven repairs. With them it is the **operative form** in section 1, solved numerically in section 6.
- The repairs are proposals of this document. The catalogue itself is unchanged.

## 1. The operative form

```math
\max_{\theta,\psi}\; \mathcal J =
\mathbb E\left[\sum_{t=0}^{H-1} \Gamma_t \Big( r_t + \lambda\,(r_t - r_{t-1}) + \varpi\,\Delta\mathcal F^{\mathrm{neq}}_t - \iota_t\,\mathcal B_t + \Theta\,(\delta_{\mathrm{commit}} - D^{\mathrm{dev}}_t) \Big) - \omega\,(\ln W_H)^{+}\right]
```

```math
r_t = \ln\tilde\Phi_{t+1} - \ln\tilde\Phi_t, \qquad \Gamma_t = \prod_{k<t}\gamma_k, \qquad r_{-1} := r_0
```

In words: grow the logarithm of capability, prefer growth that speeds up, keep free energy, pay interest on debt pushed to later steps, make plans that your later self will keep, and do not trip your own audit.

Subject to:

| # | Constraint | Statement | Source |
|---|------------|------------------------------|---------------|
| 1 | Positivity | $`\tilde\Phi_t > 0`$ | added (R1) |
| 2 | Floors | $`s_{\mathrm{debt}} \le s^{\ast}_{\mathrm{debt}}`$, $`s_{\mathrm{qual}} \ge q_{\min}`$, $`O_t \ge O_{\min}`$ | Eqs. 7, 20, 21 |
| 3 | Reflexive fixed point | $`\theta^\star = \mathcal T_{\mathrm{ref}}(\theta^\star)`$ with $`L\,\varepsilon < 1`$ | Eqs. 28, 65, repaired (R4) |
| 4 | Cycle consistency | $`\mathcal L_{\mathrm{cyc}} \le \delta_{\mathrm{cyc}}`$ | Eq. 65 |
| 5 | Observability | every quantity used above is logged in $`\delta_t`$ | Eq. 70 |
| 6 | Ledger | $`\varepsilon^{\mathrm{ledger}}_t = T_t \Sigma_t`$, $`\Sigma_t \ge 0`$ | Eq. 89 |
| 7 | Fluctuation relation | $`\langle e^{-\sigma_t}\rangle = 1`$ with $`\Sigma_t = \langle\sigma_t\rangle`$ | Eq. 89, repaired (R5) |
| 8 | Audit | $`W_n < 1/\alpha`$ on centred, bounded residuals | Eq. 90, repaired (R6) |
| 9 | Landauer floor | $`\Delta s_{\mathrm{res},t} \ge T_t\,[H(X_t \mid \mathbb L_t) + D_{\mathrm{KL}}(p_t \Vert q_t)]`$ | Eq. 91 |
| 10 | Time consistency | $`D^{\mathrm{dev}}_t \le \delta_{\mathrm{commit}}`$ | Eq. 81 |
| 11 | Honest prices | internal prices are martingales; calibration is tested separately, with tolerance $`\ge z_\alpha\sqrt{p(1-p)/n_{\mathrm{eff}}}`$ | Eq. 107 |
| 12 | Kelly bound | $`f_t \le f^\ast_t = \arg\max_f \mathbb E[\ln(1+f\Delta_t)]`$ | Eq. 108 |

### The seven repairs

| | Printed | Problem | Repair |
|---|------------------|------------------------|------------------------|
| R1 | $`\ln\tilde\Phi`$ with no condition (Eq. 108) | $`\tilde\Phi`$ can be zero or negative because debt and penalties are subtracted | require $`\tilde\Phi > 0`$ |
| R2 | $`\lambda r_t^2`$ (Eqs. 108, 112) | not an acceleration; rewards variance and losses, and is unbounded as the stake goes to 1 | $`\lambda(r_t - r_{t-1})`$, the second difference of $`\ln\tilde\Phi`$, as in Eq. 5 |
| R3 | terms with index $`t`$ outside the sum; discount $`\gamma_t^t`$ (Eq. 112) | undefined for a whole trajectory; wrong discount when $`\gamma_t`$ varies | all step terms inside the sum, discount $`\Gamma_t`$ |
| R4 | $`\lVert\partial B_{\mathrm{self}}/\partial\theta\rVert \le \varepsilon < 1`$ (Eq. 28) | not sufficient for a unique fixed point | bound the slope of the whole map: $`L\varepsilon < 1`$, $`L`$ = sensitivity of the best response to $`B_{\mathrm{self}}`$ |
| R5 | $`\langle e^{-\Sigma_t}\rangle = 1`$ (Eq. 89) | $`\Sigma_t`$ is already a mean; the relation holds for the value on each trajectory | use $`\sigma = \ln(P^F/P^R)`$, $`\Sigma = \langle\sigma\rangle`$ |
| R6 | stake on the raw residual (Eq. 90) | an honest agent has mean residual $`T\Sigma \ge 0`$, so it is convicted too | subtract the dissipation expected given the past; bound the residual; fix the stake, at most 1/bound, before the residual is seen |
| R7 | $`\eta_{\mathrm{vis}}\,\mathrm{VisInfo}(\Pi(\delta_t))`$ (Eq. 112) | no formula for the chart readings; paying for good-looking charts invites gaming | keep charts as constraint 5, not as reward |

## 2. The latest printed form and why it is not the operative one

```math
\mathcal J_{v12} = \mathcal J_{v11} + \alpha_{\mathrm{hyp}}\mathcal H_{\mathrm{spec}} + \alpha_{\mathrm{curv}}\mathcal K + \alpha_{\mathrm{frac}}\dim_H F + \alpha_\phi\,\phi + \alpha_{\mathrm{prime}}\dim_H(\mathbb P) + \alpha_{\mathrm{tern}}\mathbb T_3 \qquad \text{(Eq. 203)}
```

Its constraints C1–C36 are Eq. 204, which inherits Eqs. 129, 152, 160 and 184.

### No plan satisfies the printed constraints

1. **C21 against C25 and C30.** C21 (Eq. 160) says that $`\mathbf{Narr}`$ has finite limits and colimits. The limit of the empty diagram is a terminal object and its colimit is an initial object. C25 forbids the first and C30 (Eq. 184) forbids both. Every topos has both, so $`\mathbf{Narr}`$ is not a topos if the openness theorems hold.
2. **C26 and C27 against C30.** A left adjoint preserves colimits, so $`\mathcal L(\emptyset)`$ is initial. A right adjoint preserves limits, so $`\mathcal R(\{\ast\})`$ is terminal. The proof of Eq. 164 also claims that $`\mathcal R(\emptyset)`$ would be initial; the adjunction does not give that.
3. **C35 is false.** It asks for $`\dim_H(\mathbb P) \in (1,2)`$. The primes are countable, so their Hausdorff dimension is 0, and no subset of a line exceeds 1.

The set of admissible plans is therefore empty from v10.0 on, and there is nothing to maximise. The idea behind C20, C25 and C30, that the catalogue has no last version, survives as a convention. It is not proved by Eqs. 158 and 166. Dropping C21, C26, C27 and C35 removes these contradictions.

### Term by term

"Constant" means that the term is the same for every plan, so it cannot change which plan is best.

| Since | Term | What it is | Verdict |
|------|------------------|------------------|---------------------------|
| v8 | $`\mathcal E_{\mathrm{emerg}}`$ | contains Kolmogorov complexity | uncomputable |
| v8 | $`\mathcal Q`$ | purity of a state that evolves unitarily | constant along the dynamics; also counted twice, since $`\mathcal E_{\mathrm{emerg}}`$ contains it |
| v8 | $`\mathcal O_H`$ | halting oracle | uncomputable |
| v8 | $`-\alpha_{\mathrm{cost}} D_{\mathrm{KL}}`$ | number | usable, but already priced by $`\Delta\mathcal F^{\mathrm{neq}}`$ |
| v9 | $`\mathcal R_{\mathrm{RH}}`$, $`\mathcal T_{\mathrm{rupture}}`$ | a tuple and a tensor of news items | not a number; not affected by the plan |
| v9 | $`\sum \mathcal N_k^{\circ m}`$ | sum of narration states | not a number |
| v9 | $`-\mathcal B_{\mathrm{verify}}`$ | number | usable after a fix: as printed it falls when discovery gets cheaper, the opposite of its description |
| v10 | $`\sum\langle\mathcal N,\mathcal N^\dagger\rangle`$ | each summand is 1 by Eq. 154 | constant |
| v10 | $`\sum\mathcal M(\mathcal R)`$ | sum of proofs | not a number |
| v10, v11 | indicators for a terminal object and arbitrage | 0 by the catalogue's own claims | constant |
| v11 | $`\eta(\mathcal N)+\varepsilon(\mathcal N)`$ | morphisms | not a number |
| v11 | $`\sum P(\mathcal N)`$ | Born probabilities | constant 1 over a complete basis |
| v11 | $`+(p - v^\ast)^2`$ | number | sign error: a maximiser would increase the calibration error the text wants to minimise |
| v12 | $`\mathcal H_{\mathrm{spec}}`$, $`\mathcal K`$, $`\mathbb T_3`$ | sets | not numbers |
| v12 | $`\phi`$, $`\dim_H(\mathbb P)`$ | numbers | constant |
| v12 | $`\dim_H F`$ | number | $`F`$ is not tied to the plan |

Three later terms could return with a definition or a sign fix: verification cost, market calibration, and complexity with a computable proxy such as compressed length.

## 3. Terms

| Symbol | Meaning | Eq. |
|---------------------------|------------------------------------|------|
| $`s_t`$ | state: capability, resource, quality, velocity, reach, debt; all $`\ge 0`$ | 2 |
| $`z_t = \ln(1+s_t)`$ | compressed state | 3 |
| $`\Phi = \alpha^\top z + z^\top B z - \kappa\,s_{\mathrm{debt}}^{\,p}`$ | capability potential: linear part, synergies $`B`$, debt cliff | 4 |
| $`\tilde\Phi = \Phi + \beta O_t - \rho_D D^{\mathrm{service}}_t - \chi u_t - \psi_{\mathrm{hack}}`$ | extended potential; $`\rho_D`$, $`u_t`$ are printed as $`\rho`$, $`U_t`$, renamed here to avoid a clash | 11 |
| $`O_t`$ | option value: expected gain above the exploration cost $`C_{\mathrm{explore}}`$ | 19 |
| $`D^{\mathrm{service}}_t`$, $`u_t`$, $`\psi_{\mathrm{hack}}`$ | debt service, uncertainty, penalty for farming a metric | 10, 11 |
| $`s^\ast_{\mathrm{debt}}`$ | debt above which more reach lowers $`\Phi`$ | 7 |
| $`\theta`$, $`\psi`$ | parameters of the policy and of the outer loop that tunes it | 9 |
| $`B_{\mathrm{self}}(\theta) = UU^\top`$ | part of $`B`$ created by the controller itself | 26 |
| $`r_t`$, $`\lambda`$ | log growth per step; weight of acceleration | 108, 5 |
| $`\gamma_t`$, $`\Gamma_t`$, $`H`$ | discount per step, accumulated discount, horizon | 5, 79 |
| $`\iota_t = \gamma_t^{-1} - 1 = \rho + g^\ast_t`$ | interest on the future: impatience $`\rho`$ plus the best growth rate $`g^\ast`$ | 79, 108 |
| $`\mathcal B_t = \sum_{h \ge 1} \gamma^h D^{\mathrm{service}}_{t+h}`$ | debt service left to later steps, up to the horizon | 84 |
| $`\pi_t(r) \propto e^{\varepsilon_r/T_t}`$, $`T_t`$ | strategy mix; temperature, set by a loop that holds the entropy of the mix at a target | 86 |
| $`\mathcal F^{\mathrm{neq}}_t = \mathcal F^{\mathrm{ref}}_t + T_t D_{\mathrm{KL}}(p_t \Vert p^{\mathrm{ref}}_t)`$ | free energy: distance of the actual mix from a reference | 88 |
| $`\sigma_t`$, $`\Sigma_t = D_{\mathrm{KL}}(P^F_t \Vert P^R_t)`$ | entropy production on one trajectory and its mean; forward against reversed play | 89 |
| $`W_n = \prod (1 + \lambda^{W}_t \hat\varepsilon_t)`$ | evidence of cheating gathered so far; $`\lambda^W`$ is the stake, $`\hat\varepsilon`$ the centred residual | 90 |
| $`D^{\mathrm{dev}}_t = \max_a Q_t(a) - Q_t(a^\star_t)`$ | what a later self gains by leaving the plan | 81 |
| $`\delta_{\mathrm{commit}}`$, $`\varpi`$, $`\Theta`$, $`\omega`$ | tolerated deviation; weights. $`\Theta(\cdot)`$ is a weight, not a step function | 84, 112 |
| $`f_t`$, $`f^\ast_t`$ | share staked, growth-optimal share | 108 |
| $`\eta = \rho(\tilde B_{\mathcal P}) / (1 + c_{\mathrm{debt}} s_{\mathrm{debt}})`$ | control parameter: coupling of the productive metrics over debt friction; growth needs $`\eta > 1`$ | 36, 95 |

## 4. Derivation

1. **Potential.** Several metrics must become one number in which synergy counts. Compress each with $`\ln(1+s)`$ so that a zero does not erase the rest, add pairwise products and subtract a debt cliff: Eq. 4. Setting $`\partial\Phi/\partial s_{\mathrm{reach}} = 0`$ gives the debt threshold, Eq. 7.
2. **Acceleration (v1).** Reward $`\Delta\Phi + \lambda\Delta^2\Phi`$, Eq. 5. Summation by parts (Eq. 6) shows what the second term does: it pays for the final speed and, with weight $`1-\gamma`$, for the speed on the way.
3. **What the controller can see (v2).** Add option value, debt service, uncertainty and a hacking penalty: $`\tilde\Phi`$, Eq. 11.
4. **From sums to growth (v7).** Actions multiply capability, and there is one run, not an ensemble. The quantity that a single run accumulates is $`\sum r_t = \ln(\tilde\Phi_H/\tilde\Phi_0)`$. So replace $`\Delta\tilde\Phi`$ by $`r_t`$. This needs $`\tilde\Phi > 0`$ (R1), and staking more than $`f^\ast`$ lowers it (Eq. 108).
5. **Acceleration again (R2).** The same replacement turns $`\Delta^2\tilde\Phi`$ into $`r_t - r_{t-1}`$, not into $`r_t^2`$. For constant $`\gamma`$, Eq. 6 then reads

   ```math
   \sum_{t=1}^{H-1}\gamma^t (r_t - r_{t-1}) = \gamma^{H-1} r_{H-1} - \gamma r_0 + (1-\gamma)\sum_{t=1}^{H-2}\gamma^t r_t .
   ```

   For independent, identical bets its mean is zero for every fixed stake, so it leaves $`f^\ast`$ alone. The printed $`\lambda r^2`$ does not: as $`f \to 1`$ a loss gives $`\ln(1-f) + \lambda\ln^2(1-f) \to +\infty`$ for every $`\lambda > 0`$.
6. **Interest on debt (v6, v7).** Discounting by $`\gamma`$ is the same as paying interest $`\iota = \gamma^{-1} - 1`$ (Eq. 79). Ramsey's rule with log utility sets $`\iota = \rho + g^\ast`$ (Eq. 108). Charging it on the service left to later steps gives $`-\iota\mathcal B`$.
7. **Thermodynamic bookkeeping (v7).** Holding the entropy of the strategy mix at a target gives the Gibbs form, with $`T`$ as the inverse multiplier (Eq. 86). Then $`\mathcal F^{\mathrm{neq}} - \mathcal F^{\mathrm{ref}} = T D_{\mathrm{KL}}`$ (Eq. 88). With equal supports $`\langle e^{-\sigma}\rangle = \sum P^F (P^R/P^F) = 1`$, so Jensen's inequality gives $`\Sigma \ge 0`$ (Eq. 89).
8. **Audit (v7).** If the honest residual has mean at most 0 given the past, the stake is fixed before the residual is seen and every factor is non-negative, $`W_n`$ is a non-negative supermartingale with $`W_0 = 1`$. Ville's inequality bounds the chance that it ever reaches $`1/\alpha`$ by $`\alpha`$ (Eq. 90). By step 7 the raw residual has a mean of at least 0, hence R6.
9. **Commitment (v6).** A plan is worth its value only if later selves follow it: $`D^{\mathrm{dev}} \le \delta_{\mathrm{commit}}`$ (Eq. 81).
10. **Self-reference (v3).** The controller changes the $`B`$ it optimises. Write its best response as $`\theta \mapsto g(B_{\mathrm{self}}(\theta))`$. If $`g`$ has Lipschitz constant $`L`$ and $`B_{\mathrm{self}}`$ has $`\varepsilon`$, the map has $`L\varepsilon`$, and Banach's theorem needs $`L\varepsilon < 1`$ (R4).

## 5. Assumptions

- The state is measurable and $`\alpha`$, $`B`$, $`\kappa`$, $`p`$ are known. In the example they are the catalogue's surrogate values, not estimates from a real project.
- $`\tilde\Phi > 0`$ along every admissible plan.
- The reversed process $`P^R`$ is defined and has the same support as $`P^F`$. If $`P^R`$ were positive where $`P^F`$ is 0, $`\langle e^{-\sigma}\rangle`$ would fall below 1; in the opposite case $`\Sigma`$ would be infinite.
- Audit residuals are bounded, and their honest mean is known.
- The outcome distribution behind the Kelly bound is known.
- "Energy", "temperature" and "entropy" are bookkeeping over probabilities. No physical claim is made.
- The weights $`\lambda, \varpi, \Theta, \omega, \beta, \rho_D, \chi`$ are choices. The catalogue gives a value only for $`\lambda`$ (0.5, in its reference code).

## 6. Worked example

The environment is the catalogue's surrogate project (section 3.1): five actions, six metrics. The [script](../../scripts/final_equation_example.py) tries every plan of six steps, solves the operative form and then tests the numeric claims made above. The logical ones, such as the contradictions in section 2, are argued there and not computed. `make final-equation` refreshes the block below; `make check-final-equation` fails if it is stale or a claim stops holding.

Chosen for illustration: $`H = 6`$, $`\beta = 0.1`$, $`\rho_D = 0.5`$, $`\chi = 1`$, $`u_t = 0.1`$, $`C_{\mathrm{explore}} = 0.5`$, $`\rho = 0.02`$, $`\varpi = \Theta = \omega = 0.1`$, $`\delta_{\mathrm{commit}} = 0.05`$, $`q_{\min} = 1`$, $`O_{\min} = 0`$ (always met, since $`O_t \ge 0`$), $`\alpha = 0.05`$, $`D^{\mathrm{service}} = 0.65\,s_{\mathrm{debt}}`$. The option value looks one step ahead and uses $`\Phi`$, because Eqs. 11 and 19 as printed define $`\tilde\Phi`$ and $`O_t`$ through each other. The free-energy, audit, Landauer and Kelly parts use small separate inputs that do not depend on the plan, so here they add to $`\mathcal J`$ without influencing the choice. The free-energy row uses only the part $`T_t D_{\mathrm{KL}}`$, with a uniform reference mix, and leaves out $`\Delta\mathcal F^{\mathrm{ref}}`$. Constraints 3, 4, 5 and 11 are not exercised: this example has no self-coupling, concept field, telemetry log or internal market.

<!-- results:begin -->
### A. The equation solved on the surrogate environment

Rates: f* = 0.2000, g* = 0.020136, ι = ρ + g* = 0.040136, γ = 1/(1 + ι) = 0.961413.
Start: s₀ = (1.0, 5.0, 2.0, 1.0, 0.5, 0.2), Φ(s₀) = 6.0690, Φ̃(s₀) = 6.2689, debt cliff s* = 15.832.

Of 5^6 = 15625 plans, 12095 are admissible. The maximiser is **CONSOLIDATE → BUILD_TOOL → BUILD_TOOL → MONETIZE → CONSOLIDATE → SHIP_CORE**.

| t | action | cap | res | qual | vel | reach | debt | Φ̃ after | r | Δr | D_dev |
|---|---------------|------|------|------|------|-------|------|-------|-------|--------|-------|
| 0 | CONSOLIDATE | 1.000 | 4.200 | 3.265 | 1.000 | 0.500 | 0.000 | 7.249 | 0.1453 | – | 0.0000 |
| 1 | BUILD_TOOL | 3.086 | 2.400 | 3.265 | 2.294 | 0.500 | 0.300 | 11.002 | 0.4172 | +0.2719 | 0.0000 |
| 2 | BUILD_TOOL | 5.171 | 0.600 | 3.265 | 3.921 | 0.500 | 0.600 | 11.496 | 0.0439 | -0.3733 | 0.0000 |
| 3 | MONETIZE | 5.171 | 2.300 | 3.265 | 3.921 | 0.500 | 0.800 | 13.682 | 0.1741 | +0.1303 | 0.0000 |
| 4 | CONSOLIDATE | 5.171 | 1.500 | 5.218 | 3.921 | 0.500 | 0.000 | 16.821 | 0.2065 | +0.0324 | 0.0000 |
| 5 | SHIP_CORE | 9.499 | 0.400 | 5.218 | 3.921 | 17.812 | 0.239 | 34.376 | 0.7148 | +0.5082 | 0.0000 |

| term of the objective | value |
|---|---|
| log growth Σγᵗ r | +1.5052 |
| acceleration λ Σγᵗ Δr | +0.2386 |
| borrowing charge −Σγᵗ ι B | -0.1570 |
| free-energy flow ϖ Σγᵗ ΔF | +0.0056 |
| commitment Θ Σγᵗ (δ − D_dev) | +0.0273 |
| audit −ω (ln W)⁺ | +0.0000 |
| **J** | **+1.6196** |

- Planning beats the one-step greedy rule here: final Φ̃ = 34.38. Greedy (SHIP_CORE → CONSOLIDATE → BUILD_TOOL → SHIP_CORE) reaches 20.65 and has no admissible action left after step 4.
- The maximiser is time-consistent: D_dev = 0 at every step, as Bellman's principle demands.
- Pointwise constraints hold: Φ̃ > 0, quality ≥ 1, debt at most 1.4 % of its cliff.
- Kelly bound holds: stake 0.15 ≤ f* = 0.20.
- Audit stays silent on this honest trace: W = 0.6676 < 1/α = 20.
- Landauer floor holds: erasing one unrecorded fair bit costs at most T ln 2 = 0.4388, and CONSOLIDATE spends 0.8 of the resource.
- Growth beats friction at the end state: η = 1.406 > 1.
- The printed core (λr² instead of λΔr) picks another plan: BUILD_TOOL → CONSOLIDATE → SHIP_CORE → MONETIZE → CONSOLIDATE → SHIP_CORE.

### B. The v1–v7 core: where a repair was needed

- Eq. 108/112, λr²: for a bet with p = 0.6 at even odds and λ = 0.25 the Kelly stake f* = 0.20 scores 0.0301, but stakes of 1 − 10⁻³, 1 − 10⁻⁹, 1 − 10⁻¹⁵ score 2.50, 35.14, 105.97. The square of a loss outgrows the loss, so without the Kelly bound the printed core is maximised by ruin.
- The same term can reward a loss: r = -0.5, λ = 3 scores +0.25.
- λΔr does not: by Eq. 6 it is a boundary term plus (1 − γ) times growth (-0.471456 = -0.471456 on a random path), and for independent identical bets its mean is 0, so f* is unchanged.
- Eq. 28: ε = 0.9 < 1 with leverage L = 2 ends at 0.0341 or 3.5659 depending on the start; the bound needed is L·ε < 1.
- With L·ε = 0.9 both starts end at 0.9000.
- Eq. 95, λ_L = ln ρ(M_t): two alternating matrices with ρ = 0 each still grow at λ_L = 0.6930 (ln 2 = 0.6931).
- Eq. 95, spinodal: the curvature on the grown branch at η = 1.05, 1.2, 2, 10 is 0.10, 0.40, 2.00, 18.00, never 0, so the printed functional gives no η_safe.
- Eq. 89 holds for the per-trajectory σ: mean Σ = 0.6349 nats, ⟨e^−σ⟩ = 1.0000. Put the mean Σ in the exponent, as printed, and it is 0.5300, not 1.
- Eq. 90 on 20 000 honest traces of 400 steps, α = 0.05: the raw residual raises a false alarm in 100.0 % of them, the residual minus its expected value in 4.60 %.

### C. The v8–v12 layers

- Eq. 115: the printed formulas have the Wolfram codes 30 → 30, 90 → 90, 100 → 105, 110 → 188, 119 → 127. Rule 110 itself is (b ∨ c) ∧ ¬(a ∧ b ∧ c), code 110.
- Eqs. 123–124: the coherence term Q is unchanged by the unitary evolution it is paired with (0.261308 before, 0.261308 after a random unitary), so along the dynamics it is a constant.
- Eq. 132: with checking cost 1 and gap 0.5, B_verify falls from 20 to 2 when discovery gets ten times cheaper. The text says that this makes the bottleneck worse.
- C35 (Eq. 204) cannot hold. Covering the n-th prime by an interval of length ε·2⁻ⁿ gives the sums Σ|I|^s = 0.0763, 6.9829 for s = 0.5, 0.1 at ε = 10⁻³ and 0.000076, 1.7540 at ε = 10⁻⁹; they go to 0 for every s > 0, so dim_H(ℙ) = 0. Box counting on the primes below 2²² gives a slope of 0.724, and no subset of a line can exceed 1.
- Eq. 199: the printed implication differs from Łukasiewicz's at U → F (printed F, Łukasiewicz U); it is Gödel's implication.
- Eq. 199: ¬(A → B) = A ∧ ¬B fails at A = B = U: left F, right U.
- Eq. 203: adding α_φ·φ = 5 × 1.618034 to every plan leaves the maximiser unchanged, as any constant does.
<!-- results:end -->

This shows that the equation can be evaluated and solved, not that it steers real projects well.

## 7. Changelog v5 → v12

From v6 on each version keeps the earlier equations and appends a part. A text comparison of the files confirms it: from v6 to v7 the front matter and the conclusion are updated and Part VII is added; from v7 to v12 only the title and subtitle change besides the appended part. Corrections are therefore made by later equations, not by edits. "Why" is the catalogue's own reason.

| Version | Eqs. | Added | Why | Assessment |
|------|------|---------------------|---------------|------------------------|
| v5.0 | 66–70 | diagnostic vector $`\delta_t`$, chart operator, objective with visual, cycle and reflexive terms | make the whole stack observable | the loss $`\mathcal L_{\mathrm{cyc}}`$ enters a maximised objective with a plus sign; it is a constraint here |
| v6.0 | 71–85 | free energy, Landauer and Carnot limits, ledger audit, commitment game, internal market | give every act a price and every promise a check | several forms were wrong and are replaced in v7 |
| v7.0 | 86–113 | entropy production as the unit of account; log-growth objective; Kelly bound; anytime audit; one bifurcation object | an external audit of v1–v6 (Table 28.1) | the computable core; needs R1–R7 |
| v8.0 | 114–130 | hyperbolic hypernetwork, cellular automata, quantum layer, halting oracle | a carrier for computation and complexity | mostly uncomputable; Eq. 129 inherits 11 of the 12 v7 conditions: it loses time consistency and turns market coherence into quantum coherence |
| v9.0 | 131–152 | mathematical and cryptographic "ruptures" as state, narration levels L0–L5 | record what broke; refuse to close (C20) | news items, reported by the catalogue and not checked here |
| v10.0 | 153–160 | narration topos, duality, no terminal object | prove that the catalogue cannot close | contradicts its own C21 |
| v11.0 | 161–184 | adjunctions, measurement, narration market, no initial object | openness in both directions | contradicts C21, C26, C27; sign error in the market term |
| v12.0 | 185–208 | curvature spectrum, fractals, golden ratio, primes, three-valued logic | a geometric and logical substrate | mostly textbook facts; C35 is false; adds nothing that a plan can influence |

Replaced inside the catalogue (Table 28.1): 5 → 108, 15 → 110, 30 → 111, 36 → 95, 45 → 104, 72 → 88, 73 → 86, 75 → 89, 76 → 91, 77 → 92, 78 → 90, 83 → 107.

File notes: v5 survives only as a figures file, so its row is taken from the text of v6. The v8 file still has the v7 title. `final-equation-v9.bak.html` differs from v9 only in title and subtitle.

### Smaller errors in v8–v12

- Eq. 115: the formulas for rules 100, 110 and 119 describe other rules. C12 relies on Rule 110, whose universality is a real theorem (Cook 2004); only the formula is wrong.
- Eq. 126: convergence follows if $`\mathcal V`$ shrinks at every step, but that premise is assumed, not shown. "Failure has measure zero" is not established.
- Eq. 188: the well-ordering of volumes holds for finite-volume hyperbolic 3-manifolds; the set defined there has infinite volume.
- Eq. 189: the order is $`\dim_H \le \dim_P \le \overline{\dim}_B`$. The printed $`\dim_B \le \dim_P`$ fails for $`\{0\} \cup \{1/n\}`$, with box dimension 1/2 and packing dimension 0.
- Eqs. 195–196: 1.8 and 1.5 cannot be Hausdorff dimensions of countable sets. The cited estimates may measure something else, such as a derived signal; the source was not checked.
- Eq. 199: the implication is Gödel's, not Łukasiewicz's.

## 8. Open problems

1. **Upper edge of the growth phase.** Eq. 95 says that debt bends the growth branch back at $`\eta_{\mathrm{safe}}`$ but gives no formula. The debt threshold of Eq. 7 stands in for it.
2. **Estimating $`L`$** for a learning controller, without which constraint 3 cannot be checked.
3. **Discounting.** $`\rho + g^\ast`$ is Ramsey's rate for goods. Log growth is already utility, whose rate would be $`\rho`$ alone. Using the sum for both may count growth twice.
4. **Units.** The Landauer constraint compares a resource with nats times temperature. A conversion rate is missing.
5. **Circular option value.** Eqs. 11 and 19 define $`\tilde\Phi`$ and $`O_t`$ through each other. Existence and uniqueness of a solution are not shown.
6. **Safety.** $`V_{\mathrm{safe}}`$ (Eq. 21) measures violations. That it decreases under the policy is not proved, so it is not yet a Lyapunov function.
7. **Honest mean of the audit.** R6 needs the expected dissipation of an honest agent, and the audited agent must not be the one that supplies it.
8. **Evidence.** The whitepaper benchmark has been rerun with our own PPO, see [benchmark/README.md](benchmark/README.md) (PR #22). At equal budget the acceleration term shows no gain in Φ. The example uses the same surrogate and is no substitute for a test on real work.
9. **Openness.** Is there a consistent structure for "no last version"? A preorder without greatest and least elements would do; a topos cannot.

Related: [equations with code and tests](../../Cybernetics/equations/README.md), which covers 21 of the catalogue's equations and found the gaps in Eqs. 28, 90 and 95.
