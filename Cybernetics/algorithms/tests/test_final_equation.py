"""Final Equation subset: identities on random input, numerical derivatives, Monte Carlo bounds."""
import math

import numpy as np
import pytest
from cybernetics import final_equation as fe

RNG = np.random.default_rng(12)
S0 = np.array([1.0, 5.0, 2.0, 1.0, 0.5, 0.2])


def bump(s, i, h):
    out = s.copy()
    out[i] += h
    return out


def test_log_compression_survives_a_zero_metric():
    s = bump(S0, fe.REACH, -S0[fe.REACH])
    assert np.isfinite(fe.potential(s)) and fe.compress(s)[fe.REACH] == 0


def test_debt_cliff_flips_the_sign_of_the_reach_gradient():
    for s in (S0, S0 * 0.5, np.array([0.2, 0.1, 0.3, 0.1, 0.4, 0.0])):
        cliff = fe.debt_cliff(s)

        def slope(debt, s=s):
            x = s.copy()
            x[fe.DEBT] = debt
            return (fe.potential(bump(x, fe.REACH, 1e-5)) - fe.potential(bump(x, fe.REACH, -1e-5))) / 2e-5

        assert slope(0.99 * cliff) > 0 > slope(1.01 * cliff)


def test_summation_by_parts_for_velocity_and_acceleration():
    for _ in range(50):
        phi, gamma = RNG.standard_normal(12), float(RNG.uniform(0.5, 1))
        for seq in (np.diff(phi), np.diff(phi, n=2)):
            left, right = fe.by_parts(seq, gamma)
            assert left == pytest.approx(right)


def test_jerk_ignores_parabolas_and_reads_cubics():
    t = np.arange(10.0)
    np.testing.assert_allclose(fe.jerk(3 * t**2 - t + 4), 0, atol=1e-9)
    np.testing.assert_allclose(fe.jerk(t**3), 6)


def test_safety_margin_is_zero_exactly_inside_the_floors():
    assert fe.safety_margin(1, 2, 3, 1, 1, 1) == 0
    assert fe.safety_margin(3, 2, 0.5, 1, 0, 1) == pytest.approx(2.5)


def test_constant_dynamics_grow_iff_radius_exceeds_one():
    m = np.array([[0.9, 0.4], [0.1, 0.8]])
    rho = np.abs(np.linalg.eigvals(m)).max()
    assert fe.lyapunov_exponent([m], 20_000) == pytest.approx(math.log(rho), abs=1e-3)


def test_radius_misses_growth_of_switching_dynamics():
    m = np.array([[0.0, 2.0], [0.0, 0.0]])
    assert np.abs(np.linalg.eigvals(m)).max() == 0
    assert fe.lyapunov_exponent([m, m.T], 20_000) == pytest.approx(math.log(2), abs=1e-3)


def test_control_parameter_crosses_one_where_growth_stops():
    for debt, grows in ((0.94, True), (0.98, False)):
        v = np.ones(5)
        for _ in range(3000):
            v = fe.productive_block() @ v / (1 + fe.C_DEBT * debt)
        assert (np.linalg.norm(v) > np.sqrt(5)) == grows == (fe.control_parameter(debt) > 1)


def test_landau_branch_is_the_minimum_with_exponent_one_half():
    grid = np.linspace(0, 3, 30_001)
    for eta in (0.5, 1.0, 1.2, 3.0):
        best = grid[np.argmin(fe.landau(grid, eta))]
        assert best == pytest.approx(fe.landau_minimum(eta), abs=1e-3)
    assert fe.landau_minimum(1.04) / fe.landau_minimum(1.01) == pytest.approx(2)


def test_landau_has_no_spinodal_above_onset():
    for eta in np.linspace(1.001, 50, 200):
        assert fe.landau_curvature(fe.landau_minimum(eta), eta) > 0
    assert fe.landau_curvature(0, 1.0) == 0


def test_avalanche_law_matches_a_simulated_branching_process():
    eta, rng, n = 0.8, np.random.default_rng(3), 100_000
    size, alive = np.ones(n), np.ones(n, dtype=int)
    while alive.any():
        alive = rng.poisson(eta * alive)
        size += alive
    s = np.arange(1, 6)
    np.testing.assert_allclose([(size == k).mean() for k in s], fe.avalanche_pmf(s, eta), atol=0.006)
    assert size.mean() == pytest.approx(1 / (1 - eta), rel=0.02)
    tail = fe.avalanche_pmf(np.array([1000, 10_000]), 1.0)
    assert math.log10(tail[1] / tail[0]) == pytest.approx(-1.5, abs=0.001)
    assert fe.avalanche_cutoff(0.99) * 0.01**2 == pytest.approx(2, rel=0.01)


def test_temperature_loop_reaches_the_entropy_target():
    payoff = np.array([1.0, 0.5, 0.2, 0.0])
    for target in (0.3, 0.7, 1.2):
        assert fe.regulate_temperature(payoff, target)[1] == pytest.approx(target, abs=1e-6)


def test_temperature_loop_refuses_what_it_cannot_reach():
    payoff = np.array([1.0, 0.5, 0.2, 0.0])
    for target in (2.0, math.log(4), 0.0, -1.0, math.nan):
        with pytest.raises(ValueError):
            fe.regulate_temperature(payoff, target)
    with pytest.raises(ValueError):                             # two tied best payoffs: entropy never falls below ln 2
        fe.regulate_temperature(np.array([1.0, 1.0, 0.0]), 0.5)
    with pytest.raises(ArithmeticError):
        fe.regulate_temperature(payoff, 0.7, steps=3)


def test_entropy_production_is_nonnegative_and_fluctuates_to_one():
    for _ in range(50):
        f, r = RNG.dirichlet(np.ones(5)), RNG.dirichlet(np.ones(5))
        sigma, average = fe.entropy_production(f, r)
        assert sigma >= 0 and average == pytest.approx(1)


def test_audit_false_alarm_rate_stays_below_alpha():
    rng, alpha = np.random.default_rng(5), 0.05
    honest = rng.uniform(-1, 1, (4000, 1000))
    assert (fe.e_process(honest, 0.5, 1).max(axis=1) >= 1 / alpha).mean() <= alpha
    forged = np.clip(honest + 0.3, -1, 1)
    assert (fe.e_process(forged, 0.5, 1).max(axis=1) >= 1 / alpha).mean() > 0.99
    with pytest.raises(ValueError):
        fe.e_process(honest, 1.5, 1)


def test_audit_without_centring_convicts_the_honest():
    rng = np.random.default_rng(6)
    dissipating = rng.uniform(-0.8, 1, (500, 1000))          # honest, mean dissipation 0.1
    assert (fe.e_process(dissipating, 0.5, 1).max(axis=1) >= 20).mean() > 0.9


def test_kelly_maximises_growth_and_overbetting_ruins():
    for p, odds in ((0.6, 1.0), (0.4, 2.0), (0.55, 0.9)):
        grid = np.linspace(0, 0.99, 9901)
        best = grid[np.argmax([fe.growth_rate(f, p, odds) for f in grid])]
        assert best == pytest.approx(fe.kelly(p, odds), abs=2e-4)
    assert fe.kelly(0.4, 1.0) == 0
    assert 0.6 * 1.5 + 0.4 * 0.5 > 1 and fe.growth_rate(0.5, 0.6, 1.0) < 0   # mean grows, capital dies


def test_small_self_coupling_does_not_imply_a_unique_fixed_point():
    from cybernetics.loops import fixed_point

    def ends(leverage):
        c = 0.9 * leverage
        return {round(fixed_point(lambda t: fe.reflexive_map(t, 0.9, leverage), c + d)[0], 6) for d in (-1.0, 1.0)}

    assert len(ends(2.0)) == 2                                # |db/dtheta| <= 0.9 < 1, two attractors
    assert ends(1.0) == {0.9}                                 # leverage * eps < 1: one
