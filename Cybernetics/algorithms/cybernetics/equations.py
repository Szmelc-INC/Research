"""Registry of the equations in equations/README.md: every entry names its code, its test and a worked number.

``fe`` lists the equation numbers of the Final Equation catalogue that an entry covers. Status:
``computed`` (as stated), ``corrected`` (the catalogue's own later repair, or preconditions added
here) or ``gap`` (computed, and the published claim does not hold as stated).
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from . import aimd, budget, collapse, deadtime, forecast, learning_rate, loops, pid, rapid
from . import final_equation as fe

STATUSES = ("computed", "corrected", "gap")


@dataclass(frozen=True)
class Equation:
    id: str
    group: str
    name: str
    tex: str
    note: str
    code: str                      # module:function inside the package
    test: str                      # test_file::test_function in algorithms/tests
    example: Callable[[], str]
    source: str = ""
    fe: tuple[int, ...] = ()
    status: str = "computed"


CONTROL, LEARN, FINAL, SELF = (
    "Control and regulation", "Learning and sharing", "Final Equation", "The autopilot's own loops")
S0 = np.array([1.0, 5.0, 2.0, 1.0, 0.5, 0.2])       # start state of the catalogue's section 3.1


def _landau() -> str:
    return (f"η = 1.2: minimum at m = {fe.landau_minimum(1.2):.4f}, curvature there "
            f"{fe.landau_curvature(fe.landau_minimum(1.2), 1.2):.3f} > 0")


def _switching() -> str:
    m = np.array([[0.0, 2.0], [0.0, 0.0]])
    return f"M and Mᵀ alternating, each with ρ = 0: λ_L = {fe.lyapunov_exponent([m, m.T], 4000):.4f} (ln 2 = 0.6931)"


def _reflexive() -> str:
    ends = [loops.fixed_point(lambda t: fe.reflexive_map(t, 0.9, 2.0), 1.8 + d)[0] for d in (-1.0, 1.0)]
    return f"ε = 0.9 < 1, leverage 2: the iteration ends at {ends[0]:.4f} or at {ends[1]:.4f}, depending on the start"


def _edge() -> str:
    x, y = learning_rate.make_problem()
    w = learning_rate.newton_opt(x, y)
    edge = 2 / np.linalg.eigvalsh(learning_rate.hessian(w, x)).max()
    _, etas, _ = learning_rate.run(x, y, learning_rate.loss_grad(w, x, y)[0], "bold-driver", 0.01 * edge)
    return (f"logistic regression: edge {edge:.4f}; the bold-driver loop starts at {0.01 * edge:.4f} "
            f"and settles at {np.median(etas[-200:]):.4f}")


def _gibbs() -> str:
    t, h = fe.regulate_temperature(np.array([1.0, 0.5, 0.2, 0.0]), 1.0)
    return f"payoffs (1, 0.5, 0.2, 0), target 1 nat: T = {t:.4f}, entropy {h:.4f}"


def _sigma() -> str:
    s, one = fe.entropy_production(np.array([0.7, 0.2, 0.1]), np.array([0.2, 0.3, 0.5]))
    return f"P_F = (0.7, 0.2, 0.1), P_R = (0.2, 0.3, 0.5): Σ = {s:.4f} nats, ⟨e^−σ⟩ = {one:.4f}"


def _audit() -> str:
    w = fe.e_process(np.full(20, 0.4), 0.5, 1.0)
    return f"stake 0.5, constant residual 0.4, α = 0.05: alarm at step {int(np.argmax(w >= 20)) + 1}"


def _variety() -> str:
    d = np.arange(4)
    h = loops.variety_bound((d[:, None] + d) % 4, np.full(4, 0.25), np.eye(4)[(-d) % 4 // 2 * 2])
    return f"4 equal disturbances, only 2 responses: H(O) = {h[0]:.0f} ≥ {h[1]:.0f} − {h[2]:.0f} bit"


def _governor() -> str:
    rows = budget.simulate(lambda t: budget.Consts().b5)
    full = next(r[0] for r in rows if r[2] >= 0.9)
    return f"default constants, steady work, true burn as estimated: 5h peak {max(r[1] for r in rows):.3f}, 90 % of the week gone after {full:.0f} h"


def _plan() -> str:
    p = budget.plan(0.51, 59, 0.19, 37.2)
    return f"u₅ = 0.51 (59 min left), u₇ = 0.19 (37.2 h left): {p.tier}, N = {p.agents}, I = {p.intensity:.2f}"


def _packets() -> str:
    q = forecast.negative_binomial_quantiles(3.0, 2.0, 7.0)
    return f"a = 3, b = 2 (mean rate 1.5), 7 steps ahead: mean 10.5, 90 % between {q[0]:.0f} and {q[-1]:.0f} packets"


def _learned_cap() -> str:
    cap = budget.BurnForecast()
    before = cap.agents(0.4, 15)
    for _ in range(8):
        cap.observe(15, 15 * 3 * budget.Consts().b5)
    return f"u₅ = 0.4, 15 min: {before} agents on the prior, {cap.agents(0.4, 15)} after eight checks at three times the burn"


def _rapid() -> str:
    a = rapid.Task("contract", value=4, stability=5, cost=2, rework=1)
    b = [rapid.Task(x, ("contract",)) for x in "xy"]
    return f"V4 I5 C2 R1 with two waiting tasks (U = 3): priority {rapid.priority(a, [a, *b]):.0f}"


EQUATIONS = [
    Equation("p-offset", CONTROL, "Offset of proportional control",
             r"e_{ss} = \frac{r - K d}{1 + K K_p}",
             "P control alone never reaches the setpoint; an integrator does.",
             "pid:p_offset", "test_control.py::test_p_offset_matches_simulation",
             lambda: f"K = 2, Kp = 2: {pid.p_offset(2.0):.3f}; with load d = −0.5: {pid.p_offset(2.0, d=-0.5):.3f}",
             "Åström & Murray 2008"),
    Equation("sensitivity", CONTROL, "Sensitivity identity",
             r"S = \frac{1}{1 + L}, \quad T = \frac{L}{1 + L}, \quad S + T = 1",
             "Rejecting disturbances and ignoring sensor noise compete at every frequency.",
             "loops:sensitivity", "test_control.py::test_sensitivities_sum_to_one",
             lambda: "L = 9: S = {:.1f}, T = {:.1f}".format(*(x.real for x in loops.sensitivity(np.array(9.0)))),
             "Åström & Murray 2008"),
    Equation("bode-integral", CONTROL, "Bode's sensitivity integral (waterbed)",
             r"\int_0^\infty \ln |S(i\omega)|\, d\omega = \pi \sum_k \operatorname{Re}(p_k)",
             "Less sensitivity here means more there. Needs a stable closed loop and a roll-off of at least 1/s².",
             "loops:bode_integral", "test_control.py::test_bode_integral_counts_unstable_poles",
             lambda: f"L = 10/((s−1)(s+3)): {loops.bode_integral(lambda s: 10 / ((s - 1) * (s + 3))) / math.pi:.4f} π",
             "Bode 1945"),
    Equation("critical-gain", CONTROL, "Dead time caps the gain",
             r"\omega_u L + \arctan(\omega_u \tau) = \pi, \quad K_{p,u} = \frac{\sqrt{1 + \omega_u^2 \tau^2}}{K}",
             "Above this gain a first-order plant with dead time oscillates with growing amplitude.",
             "deadtime:critical_gain", "test_control.py::test_critical_gain_separates_decay_from_growth",
             lambda: "K = 2, τ = 5, L = 1: Kp,u = {:.4f} at ω = {:.4f}".format(*deadtime.critical_gain(5, 2, 1)),
             "applied-cybernetics §3.2"),
    Equation("discrete-gain", CONTROL, "Gain limit of a delayed step loop",
             r"x_{k+1} = x_k - g\, x_{k-D} \ \text{is stable iff}\ 0 < g < 2 \sin\frac{\pi}{2(2D + 1)}",
             "D = decisions taken before the first effect shows. The rule of thumb π/(2D+1) is the small-angle form "
             "and too generous for small D.",
             "deadtime:discrete_gain_limit", "test_control.py::test_discrete_gain_limit_is_the_unit_circle",
             lambda: "D = 0, 1, 2, 3: " + ", ".join(f"{deadtime.discrete_gain_limit(d):.3f}" for d in range(4)),
             "Research/Skills/feedback-loops"),
    Equation("contraction", CONTROL, "Contraction",
             r"\lVert g(a) - g(b) \rVert \le q \lVert a - b \rVert,\ q < 1 \ \Rightarrow\ x_k \to x^\ast",
             "The reason why iterating settles at all.",
             "loops:fixed_point", "test_control.py::test_contraction_converges_at_rate_q",
             lambda: "x ← cos x from 0.3: {:.6f} after {} steps".format(*loops.fixed_point(math.cos, 0.3)),
             "Banach 1922"),
    Equation("kalman", CONTROL, "Steady Kalman gain",
             r"P = \frac{a^2 P r}{P + r} + q, \quad k = \frac{P}{P + r}",
             "Estimation is feedback on the prediction error; the gain is the trust in the sensor.",
             "loops:kalman_steady_state", "test_control.py::test_kalman_gain_and_error_variance",
             lambda: "a = 0.95, q = 0.1, r = 1: k = {:.4f}, P = {:.4f}".format(*loops.kalman_steady_state(0.95, 0.1, 1)),
             "Kalman 1960"),
    Equation("requisite-variety", CONTROL, "Law of requisite variety",
             r"H(O) \ge H(D) - H(R)",
             "Needs a table in which one fixed response cannot merge two disturbances into one outcome.",
             "loops:variety_bound", "test_control.py::test_requisite_variety_holds_for_random_regulators",
             _variety, "Ashby 1956"),
    Equation("gd-edge", LEARN, "Stability edge of gradient descent",
             r"0 < \eta < \frac{2}{\lambda_{\max}(H)}",
             "The learning rate is a loop gain; a controller around it finds this edge without knowing H.",
             "learning_rate:run", "test_control.py::test_learning_rate_loop_finds_the_edge",
             _edge, "applied-cybernetics §6.1"),
    Equation("packet-forecast", LEARN, "Bayesian forecast of a flow",
             r"\lambda \sim \Gamma(a, b), \quad N_h \mid \lambda \sim \mathrm{Poisson}(h \lambda) \ \Rightarrow\ "
             r"\mathbb E[N_h] = \frac{a h}{b}, \quad \operatorname{Var}[N_h] = \frac{a h}{b}\left(1 + \frac{h}{b}\right)",
             "What a counter will show h steps ahead. The first term is luck and grows like h; the second is ignorance "
             "of the rate and grows like h². [Note](../notes/forecasting.md).",
             "forecast:negative_binomial_quantiles",
             "test_forecast.py::test_negative_binomial_is_the_gamma_poisson_predictive", _packets,
             "Gelman et al., Bayesian Data Analysis, §2.6"),
    Equation("conformal-gain", LEARN, "Calibration as a loop with dead time",
             r"o_{t+1} = o_t + g\, s\, (\tau - \mathbf 1[y_t \le q_t + o_t]), \quad g = \frac{1}{3h} < "
             r"2 \sin\frac{\pi}{2(2h - 1)}",
             "The offset o integrates the misses of quantile τ. A forecast h steps ahead is judged h steps later, so the "
             "loop has dead time D = h − 1 and its gain must fall like 1/h. s is the spread of the h-step flow.",
             "forecast:conformal_gain", "test_forecast.py::test_conformal_gain_stays_inside_the_dead_time_limit",
             lambda: ", ".join(f"h = {h}: g = {forecast.conformal_gain(h):.3f} (limit "
                               f"{deadtime.discrete_gain_limit(h - 1):.3f})" for h in (1, 6, 24)),
             "after Gibbs & Candès 2021"),
    Equation("jain", LEARN, "Jain's fairness index",
             r"J(x) = \frac{(\sum_i x_i)^2}{n \sum_i x_i^2}",
             "Of the four linear laws with one-bit feedback only AIMD drives it to 1 and stays efficient.",
             "aimd:jain", "test_control.py::test_only_aimd_is_fair_and_efficient",
             lambda: f"rates (80, 5): J = {aimd.jain(np.array([80.0, 5.0])):.4f}; after AIMD: "
                     f"{np.mean([aimd.jain(x) for x in aimd.simulate('AIMD')[-200:]]):.4f}",
             "Chiu & Jain 1989"),
    Equation("model-collapse", LEARN, "Model collapse with real data in the loop",
             r"\bar v = \frac{p (1 - \delta)}{p + (1 - p)\, \delta}, \quad \delta = \frac{1}{n (2 - p)}, "
             r"\qquad p = 0:\ \mathbb E[v_t] = \left(\frac{n - 1}{n}\right)^{t}",
             "A Gaussian refitted to n samples, a share p of them real; v is the fitted variance over the true one. For "
             "large n at a fixed count k = pn, v̄ → k / (k + ½): then the count matters, not the share. "
             "[Note](../notes/model-collapse.md).",
             "collapse:settled_variance", "test_collapse.py::test_real_data_holds_the_variance_at_the_fixed_point",
             lambda: f"n = 100: v̄ = {collapse.settled_variance(100, 0):.0f} without real data, "
                     f"{collapse.settled_variance(100, 1):.4f} with one real sample per generation, "
                     f"{collapse.settled_variance(100, 5):.4f} with five"),
    Equation("fe-potential", FINAL, "Capability potential",
             r"z = \ln(1 + s), \quad \Phi(s) = \alpha^\top z + z^\top B z - \kappa\, s_{\text{debt}}^{\,p}",
             "Log compression keeps one metric at zero from erasing the rest.",
             "final_equation:potential", "test_final_equation.py::test_log_compression_survives_a_zero_metric",
             lambda: f"start state of section 3.1: Φ = {fe.potential(S0):.4f}", fe=(2, 3, 4)),
    Equation("fe-debt-cliff", FINAL, "Debt-cliff threshold",
             r"s_{\text{debt}}^{\ast} = \exp\left(\frac{\alpha_{r} + 2 \sum_{j \ne \text{debt}} \tilde B_{r j} "
             r"\ln(1 + s_j)}{2\, |\tilde B_{r,\text{debt}}|}\right) - 1",
             "Above it more reach (index r) lowers Φ. B̃ is the symmetrised B.",
             "final_equation:debt_cliff", "test_final_equation.py::test_debt_cliff_flips_the_sign_of_the_reach_gradient",
             lambda: f"start state: {fe.debt_cliff(S0):.3f}", fe=(7,)),
    Equation("fe-by-parts", FINAL, "Summation by parts for acceleration and jerk",
             r"\sum_{t=1}^{H} \gamma^{t-1} \Delta y_t = \gamma^{H-1} y_H - y_0 + (1 - \gamma) "
             r"\sum_{t=1}^{H-1} \gamma^{t-1} y_t",
             "y = ΔΦ gives Eq. 6, y = Δ²Φ gives Eq. 24: rewarding curvature is rewarding the end plus early speed.",
             "final_equation:by_parts", "test_final_equation.py::test_summation_by_parts_for_velocity_and_acceleration",
             lambda: "y = (1, 2, 4), γ = 0.9: {:.2f} = {:.2f}".format(*fe.by_parts(np.array([1.0, 2.0, 4.0]), 0.9)),
             fe=(6, 24)),
    Equation("fe-jerk", FINAL, "Capability jerk",
             r"\Delta^3 \Phi_t = \Phi_t - 3 \Phi_{t-1} + 3 \Phi_{t-2} - \Phi_{t-3}",
             "Reads a change of acceleration, and is blind to any steady acceleration.",
             "final_equation:jerk", "test_final_equation.py::test_jerk_ignores_parabolas_and_reads_cubics",
             lambda: f"Φ = t³: {fe.jerk(np.arange(5.0) ** 3)[0]:.0f}; Φ = t²: {fe.jerk(np.arange(5.0) ** 2)[0]:.0f}",
             fe=(22,)),
    Equation("fe-safety", FINAL, "Safety margin",
             r"V = [s_{\text{debt}} - s^{\ast}]_+ + [q_{\min} - s_{\text{qual}}]_+ + [O_{\min} - O]_+",
             "Zero inside the floors. It is a barrier; the catalogue does not prove that it decreases, so it is not yet a "
             "Lyapunov function.",
             "final_equation:safety_margin",
             "test_final_equation.py::test_safety_margin_is_zero_exactly_inside_the_floors",
             lambda: f"debt 3 of 2, quality 0.5 of 1, options 0 of 1: V = {fe.safety_margin(3, 2, 0.5, 1, 0, 1)}", fe=(21,)),
    Equation("fe-contraction", FINAL, "Contraction bound of the reflexive fixed point",
             r"\left\lVert \frac{\partial B_{\text{self}}}{\partial \theta} \right\rVert_F \le \varepsilon < 1",
             "The catalogue calls this sufficient for a unique fixed point. It is not: the slope of the whole map is ε times "
             "the sensitivity of the best response, and that product must stay below 1. The counterexample has "
             "B_self ≥ 0, as Eq. 26 requires.",
             "final_equation:reflexive_map",
             "test_final_equation.py::test_small_self_coupling_does_not_imply_a_unique_fixed_point",
             _reflexive, fe=(28,), status="gap"),
    Equation("fe-lyapunov", FINAL, "Lyapunov exponent and spectral radius",
             r"\lambda_L = \lim_{T \to \infty} \frac{1}{T} \ln \frac{\lVert \delta\Phi_T \rVert}{\lVert \delta\Phi_0 \rVert}, "
             r"\qquad \lambda_L = \ln \rho(M)",
             "The definition (Eq. 34) holds. The gap is Eq. 95, which sets λ_L = ln ρ(M_t): true for a constant M or a scalar "
             "one, but for a changing matrix it can miss real growth. A monitor must follow the product, not the radius "
             "of each step.",
             "final_equation:lyapunov_exponent", "test_final_equation.py::test_radius_misses_growth_of_switching_dynamics",
             _switching, fe=(33, 34, 95), status="gap"),
    Equation("fe-control-parameter", FINAL, "Control parameter of the phase diagram",
             r"\eta = \frac{\rho(\tilde B_{\mathcal P})}{1 + c_{\text{debt}}\, s_{\text{debt}}}",
             "Published as the order parameter (Eq. 36), relabelled by Eq. 95. Growth beats friction above 1.",
             "final_equation:control_parameter",
             "test_final_equation.py::test_control_parameter_crosses_one_where_growth_stops",
             lambda: f"debt 0 / 0.2 / 2: η = {fe.control_parameter(0):.3f} / {fe.control_parameter(0.2):.3f} / "
                     f"{fe.control_parameter(2):.3f}", fe=(36,), status="corrected"),
    Equation("fe-landau", FINAL, "Landau functional",
             r"F(m) = \frac{a (1 - \eta)}{2} m^2 + \frac{u}{4} m^4, \quad m^\ast = \sqrt{a (\eta - 1) / u}",
             "The onset at η = 1 and the exponent 1/2 hold. The upper boundary η_safe does not follow from the "
             "printed functional: at fixed η the curvature on the grown branch is 2a(η − 1) > 0 for every η > 1. The "
             "catalogue says that a debt coupling bends the branch back to a spinodal, but gives no formula for it.",
             "final_equation:landau_minimum", "test_final_equation.py::test_landau_has_no_spinodal_above_onset",
             _landau, fe=(37, 95), status="gap"),
    Equation("fe-avalanche", FINAL, "Burst sizes near criticality",
             r"P(s) = \frac{e^{-\eta s} (\eta s)^{s-1}}{s!} \sim s^{-3/2} e^{-s / s_c}, \quad s_c \approx \frac{2}{(1 - \eta)^2}",
             "Eq. 97 gives the scaling form; a branching process with Poisson offspring is a model that has exactly it.",
             "final_equation:avalanche_pmf", "test_final_equation.py::test_avalanche_law_matches_a_simulated_branching_process",
             lambda: f"cutoff at η = 0.9 / 0.99: {fe.avalanche_cutoff(0.9):.0f} / {fe.avalanche_cutoff(0.99):.0f}", fe=(97,)),
    Equation("fe-gibbs", FINAL, "Temperature as a regulated variable",
             r"\pi(r) = \frac{e^{\varepsilon_r / T}}{Z}, \quad \lambda_{t+1} = \lambda_t\, e^{\eta (H(\pi_t) - \bar H)}, "
             r"\quad T = 1 / \lambda",
             "A feedback loop that holds the exploration level. The target must lie strictly between ln m (m = number of tied "
             "best payoffs) and ln n: a setpoint outside the reachable range drives T to 0 or infinity. Replaces Eq. 73.",
             "final_equation:regulate_temperature", "test_final_equation.py::test_temperature_loop_reaches_the_entropy_target",
             _gibbs, fe=(73, 86), status="corrected"),
    Equation("fe-entropy-production", FINAL, "Entropy production and its fluctuation relation",
             r"\Sigma = D_{\mathrm{KL}}(P^F \Vert P^R) \ge 0, \quad \langle e^{-\sigma} \rangle = 1",
             "Only the Σ term of the ledger is computed, not the full balance of Eq. 89.",
             "final_equation:entropy_production",
             "test_final_equation.py::test_entropy_production_is_nonnegative_and_fluctuates_to_one", _sigma, fe=(89,)),
    Equation("fe-audit", FINAL, "Anytime-valid audit",
             r"W_n = \prod_{t \le n} (1 + \lambda_t \hat\varepsilon_t), \quad \text{alarm iff } W_n \ge 1 / \alpha",
             "False alarms stay below α only if the honest residual has mean ≤ 0 and every factor is ≥ 0. By Eq. 89 honest "
             "dissipation has mean ≥ 0, so subtract its expected value first; without that the audit convicts the honest.",
             "final_equation:e_process", "test_final_equation.py::test_audit_false_alarm_rate_stays_below_alpha",
             _audit, fe=(90,), status="corrected"),
    Equation("fe-kelly", FINAL, "Kelly bound",
             r"f^\ast = \arg\max_f \mathbb E[\ln(1 + f \Delta)] = p - \frac{1 - p}{b}",
             "Corrects the ensemble objective of Eq. 5: past f* the mean still grows while the typical run is ruined. The "
             "closed form is for a bet at odds b.",
             "final_equation:kelly", "test_final_equation.py::test_kelly_maximises_growth_and_overbetting_ruins",
             lambda: f"p = 0.6, even odds: f* = {fe.kelly(0.6, 1):.2f}, growth {fe.growth_rate(0.2, 0.6, 1):.4f}; "
                     f"at f = 0.5: {fe.growth_rate(0.5, 0.6, 1):.4f}", fe=(5, 108), status="corrected"),
    Equation("budget-plan", SELF, "Budget planner",
             r"I = \frac{1 - u_7}{0.2\, (T_7 / 5) \cdot 0.5}, \quad N = \min\left(\lceil 8 I \rceil, "
             r"\left\lfloor \frac{0.89 - u_5}{0.0043 \cdot \min(15, t_5)} \right\rfloor\right)",
             "A proportional pace law under a predictive safety cap. Clamps and cutoffs are in the code and in "
             "[the loop card](../loops/budget-planner.md).",
             "budget:plan", "test_regulators.py::test_plan_agrees_with_the_go_golden_cases", _plan, "Agentic-101 `5b41971`"),
    Equation("budget-closed-loop", SELF, "Budget planner in closed loop",
             r"u_{5,k+1} = u_{5,k} + N(u_k)\, b\, \Delta t, \quad u_{7,k+1} = u_{7,k} + 0.2\, \Delta u_{5,k}",
             "The cap keeps the 5h window below 0.89 as long as the true burn is at most the estimated one. The pace law "
             "saturates at its floor of one agent, which alone spends the weekly allowance in 19 hours of work.",
             "budget:simulate", "test_regulators.py::test_agent_count_cannot_pace_the_week", _governor),
    Equation("budget-learned-cap", SELF, "Budget cap from a forecast",
             r"N_5 = \max\{n : u_5 + e^{m} Q_{0.95}(n\, \Delta t) \le 0.89\}",
             "The constant burn is replaced by the 95 % quantile of a learned forecast; m is the margin of a second loop "
             "that counts misses. Simulation only. [Note](../notes/forecasting.md).",
             "budget:BurnForecast", "test_forecast.py::test_burn_forecast_learns_the_true_burn", _learned_cap),
    Equation("rapid-priority", SELF, "RAPID priority",
             r"\text{priority} = \frac{U \cdot V \cdot I}{C \cdot R}",
             "U counts the waiting tasks, the other factors are scored 1–5. A heuristic, not an optimum.",
             "rapid:priority", "test_regulators.py::test_priority_counts_the_waiting_tasks", _rapid,
             "[notes/rapid.md](../notes/rapid.md)"),
]
