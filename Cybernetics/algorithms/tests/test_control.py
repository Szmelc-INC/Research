"""Classical loops: every test checks a property that the code does not simply restate."""
import math

import numpy as np
import pytest
from cybernetics import aimd, deadtime, homeostat, learning_rate, loops, pid


def test_p_offset_matches_simulation():
    t, y, _ = pid.simulate_pid(2.0, 0.0, 0.0)
    m = pid.step_metrics(t, y)
    assert m["e_ss_before_dist"] == pytest.approx(pid.p_offset(2.0), abs=0.01)
    assert m["e_ss_after_dist"] == pytest.approx(pid.p_offset(2.0, d=pid.D_STEP), abs=0.01)


def test_integral_action_removes_offset():
    t, y, _ = pid.simulate_pid(2.0, 0.5, 0.0)
    m = pid.step_metrics(t, y)
    assert abs(m["e_ss_before_dist"]) < 0.01 and abs(m["e_ss_after_dist"]) < 0.01


def test_controller_respects_saturation():
    _, _, u = pid.simulate_pid(50.0, 5.0, 0.0)
    assert np.abs(u).max() <= pid.U_MAX


def test_anti_windup_limits_overshoot_after_saturation():
    # u_max = 0.6 barely holds the setpoint (0.5 needed), so the loop saturates for seconds and the integral winds up
    over = {}
    for on in (True, False):
        t, y, u = pid.simulate_pid(2.0, 0.5, 0.0, u_max=0.6, anti_windup=on)
        assert (np.abs(u[t < 5]) >= 0.6).mean() > 0.5          # the case really saturates
        over[on] = pid.step_metrics(t, y)["overshoot_pct"]
    assert over[True] < 0.5 * over[False]


def test_derivative_lowers_overshoot():
    pi, pid_ = (pid.step_metrics(*pid.simulate_pid(2.0, 0.5, kd)[:2])["overshoot_pct"] for kd in (0.0, 1.0))
    assert 0 < pid_ < 0.8 * pi


def test_critical_gain_separates_decay_from_growth():
    ku, w = deadtime.critical_gain(pid.TAU, pid.K_PLANT, 1.0)
    assert w * 1.0 + math.atan(w * pid.TAU) == pytest.approx(math.pi)
    assert deadtime.envelope_ratio(*deadtime.simulate_delay(0.9 * ku, 1.0)) < 1
    assert deadtime.envelope_ratio(*deadtime.simulate_delay(1.1 * ku, 1.0)) > 1


@pytest.mark.parametrize("delay", range(12))
def test_discrete_gain_limit_is_the_unit_circle(delay):
    g = deadtime.discrete_gain_limit(delay)
    assert deadtime.discrete_spectral_radius(0.999 * g, delay) < 1 < deadtime.discrete_spectral_radius(1.001 * g, delay)


def test_sensitivities_sum_to_one():
    s, t = loops.sensitivity(np.array([0.1 + 2j, -0.5 + 0.1j, 30.0]))
    np.testing.assert_allclose(s + t, 1)


def test_bode_integral_counts_unstable_poles():
    assert loops.bode_integral(lambda s: 10 / ((s + 1) * (s + 2))) == pytest.approx(0, abs=1e-4)
    assert loops.bode_integral(lambda s: 10 / ((s - 1) * (s + 3))) == pytest.approx(math.pi, abs=1e-4)


def test_contraction_converges_at_rate_q():
    x, _ = loops.fixed_point(math.cos, 0.3)
    assert math.cos(x) == pytest.approx(x)
    a, b = loops.fixed_point(lambda v: 0.5 * v + 1, 0.0), loops.fixed_point(lambda v: 0.9 * v + 1, 0.0)
    assert a[0] == pytest.approx(2) and b[0] == pytest.approx(10) and a[1] < b[1]
    with pytest.raises(ArithmeticError):
        loops.fixed_point(lambda v: -v + 1, 0.0)


def test_kalman_gain_and_error_variance():
    a, q, r = 0.95, 0.1, 1.0
    gain, prior = loops.kalman_steady_state(a, q, r)
    rng = np.random.default_rng(0)
    n = 200_000
    x = np.zeros(n)
    x[0] = math.sqrt(q) * rng.standard_normal()
    w = math.sqrt(q) * rng.standard_normal(n)
    for i in range(1, n):
        x[i] = a * x[i - 1] + w[i]
    means, gains = loops.kalman_filter(x + rng.standard_normal(n), a, q, r)
    assert gains[-1] == pytest.approx(gain)
    assert np.mean((means - x) ** 2) == pytest.approx((1 - gain) * prior, rel=0.02)


def test_requisite_variety_holds_for_random_regulators():
    rng = np.random.default_rng(1)
    for _ in range(300):
        nd, nr = int(rng.integers(2, 7)), int(rng.integers(1, 7))
        table = np.stack([rng.permutation(nd + 2)[:nd] for _ in range(nr)], axis=1)
        ho, hd, hr = loops.variety_bound(table, rng.dirichlet(np.ones(nd)), rng.dirichlet(np.ones(nr) * 0.3, nd))
        assert ho >= hd - hr - 1e-9
    d = np.arange(4)
    ho, hd, hr = loops.variety_bound((d[:, None] + d) % 4, np.full(4, 0.25), np.eye(4)[(-d) % 4])
    assert (ho, hd, hr) == pytest.approx((0, 2, 2))       # full variety: perfect regulation
    with pytest.raises(ValueError):
        loops.variety_bound(np.zeros((2, 1)), np.full(2, 0.5), np.ones((2, 1)))


def test_second_loop_recovers_often_and_the_single_loop_never():
    """Not always: the 200-seed study (homeostat_robustness.py) measures about 72 % per change."""
    ultra = [e["max_re_eig_at_end"] < 0 for s in range(5, 13) for e in homeostat.homeostat(True, s)[4][1:]]
    assert 0.4 < np.mean(ultra) < 1
    assert all(e["max_re_eig_at_end"] >= 0 for e in homeostat.homeostat(False, 7)[4][1:])


def test_gradient_descent_diverges_above_two_over_curvature():
    lam = np.array([1.0, 10.0])
    for eta, stable in ((1.99 / 10, True), (2.01 / 10, False)):
        w = np.ones(2)
        for _ in range(2000):
            w = w - eta * lam * w
        assert (np.abs(w).max() < 1) == stable


def test_learning_rate_loop_finds_the_edge():
    x, y = learning_rate.make_problem()
    w = learning_rate.newton_opt(x, y)
    star, _ = learning_rate.loss_grad(w, x, y)
    edge = 2 / np.linalg.eigvalsh(learning_rate.hessian(w, x)).max()
    _, etas, reached = learning_rate.run(x, y, star, "bold-driver", 0.01 * edge)
    assert reached is not None
    assert np.median(etas[-200:]) == pytest.approx(edge, rel=0.1)


def test_only_aimd_is_fair_and_efficient():
    tail = {law: aimd.simulate(law)[-200:] for law in aimd.LAWS}
    fair = {law: np.mean([aimd.jain(x) for x in xs]) for law, xs in tail.items()}
    assert fair["AIMD"] > 0.99 and max(fair[k] for k in fair if k != "AIMD") < 0.9
    assert tail["AIMD"].sum(axis=1).mean() > 0.7 * aimd.C
