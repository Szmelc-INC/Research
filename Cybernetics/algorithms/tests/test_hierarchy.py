import math

import numpy as np

from algorithms.cybernetics.hierarchy import (
    LoopLevel,
    check_exact_stability,
    check_level_small_gain,
    evaluate_grid_2level,
    safe_gain_bound_delayed_2level,
    simulate_hierarchy,
    spectral_radius,
)


def test_2level_delay_free_exact_matches_small_gain():
    a0, b0 = 0.8, 1.0
    g_crit = (1.0 - a0) / b0
    for m in (1, 2, 4, 8, 10, 16):
        lvls_stable = [LoopLevel(a=a0, b=b0), LoopLevel(a=1.0, g=0.95 * g_crit, m=m, d=0)]
        exact_ok, rho_s = check_exact_stability(lvls_stable)
        sg_ok, _ = check_level_small_gain(lvls_stable)
        assert exact_ok and sg_ok
        assert rho_s < 1.0

        lvls_unstable = [LoopLevel(a=a0, b=b0), LoopLevel(a=1.0, g=1.05 * g_crit, m=m, d=0)]
        exact_ok_u, rho_u = check_exact_stability(lvls_unstable)
        sg_ok_u, _ = check_level_small_gain(lvls_unstable)
        assert not exact_ok_u and not sg_ok_u
        assert rho_u > 1.0

def test_2level_grid_zero_false_stable_and_zero_rejection_delay_free():
    a0, b0 = 0.8, 1.0
    g_crit = (1.0 - a0) / b0
    gains = np.linspace(0.05 * g_crit, 1.8 * g_crit, 36)
    ratios = (1, 2, 4, 8, 12, 16)
    stats = evaluate_grid_2level(a=a0, b=b0, gains=gains, ratios=ratios, d_blocks=0, a_o=1.0)
    assert stats["false_stable"] == 0
    assert stats["false_reject"] == 0
    assert stats["rejected_share_of_stable"] == 0.0

def test_2level_leaky_outer_exact_vs_small_gain():
    a0, b0, a1 = 0.75, 1.2, 0.3
    g_sg = (1.0 - a0) * (1.0 - a1) / b0
    for m in (1, 3, 7, 12):
        ok1, _ = check_exact_stability([LoopLevel(a=a0, b=b0), LoopLevel(a=a1, g=0.98 * g_sg, m=m)])
        sg1, _ = check_level_small_gain([LoopLevel(a=a0, b=b0), LoopLevel(a=a1, g=0.98 * g_sg, m=m)])
        assert ok1 and sg1

        g_exact = (1.0 - a0) * (1.0 - (a0**m) * a1) / (b0 * (1.0 - a0**m))
        ok2, _ = check_exact_stability([LoopLevel(a=a0, b=b0), LoopLevel(a=a1, g=1.02 * g_exact, m=m)])
        sg2, _ = check_level_small_gain([LoopLevel(a=a0, b=b0), LoopLevel(a=a1, g=1.02 * g_exact, m=m)])
        assert not ok2 and not sg2

def test_2level_sensor_delay_closed_form_matches_monodromy():
    a0, b0 = 0.8, 1.0
    for m in (1, 2, 4, 8, 10, 16):
        g_max = safe_gain_bound_delayed_2level(a=a0, b=b0, m=m, d=m, a_o=1.0)
        am = a0**m
        u_plus = (math.sqrt(am * am - 2.0 * am + 5.0) - (1.0 + am)) / 2.0
        expected = u_plus * (1.0 - a0) / (b0 * (1.0 - am))
        assert math.isclose(g_max, expected, rel_tol=1e-11)

        st_below, _ = check_exact_stability([LoopLevel(a=a0, b=b0), LoopLevel(a=1.0, g=0.99 * g_max, m=m, d=m)])
        st_above, _ = check_exact_stability([LoopLevel(a=a0, b=b0), LoopLevel(a=1.0, g=1.01 * g_max, m=m, d=m)])
        assert st_below
        assert not st_above

        g_crit = (1.0 - a0) / b0
        assert 0.9 * g_crit > g_max
        naive_ok, _ = check_level_small_gain([LoopLevel(a=a0, b=b0), LoopLevel(a=1.0, g=0.9 * g_crit, m=m, d=m)])
        exact_ok, _ = check_exact_stability([LoopLevel(a=a0, b=b0), LoopLevel(a=1.0, g=0.9 * g_crit, m=m, d=m)])
        assert naive_ok
        assert not exact_ok

def test_periodic_product_counterexample():
    """Verify why product of matrices must be used rather than per-step spectral radius."""
    F0 = np.array([[0.0, 2.0], [0.0, 0.0]])
    F1 = np.array([[0.0, 0.0], [2.0, 0.0]])
    assert spectral_radius(F0) == 0.0
    assert spectral_radius(F1) == 0.0
    assert spectral_radius(F1 @ F0) == 4.0

def test_n3_and_n4_levels_delay_free_and_delayed():
    lvls3_safe = [
        LoopLevel(a=0.8, b=1.0),
        LoopLevel(a=1.0, g=0.10, m=3, d=0),
        LoopLevel(a=1.0, g=0.20, m=3, d=0),
    ]
    exact3, rho3 = check_exact_stability(lvls3_safe)
    assert exact3 and rho3 < 1.0

    lvls3_delayed_unstable = [
        LoopLevel(a=0.8, b=1.0),
        LoopLevel(a=1.0, g=0.15, m=3, d=3),
        LoopLevel(a=1.0, g=0.25, m=3, d=0),
    ]
    exact3_d, rho3_d = check_exact_stability(lvls3_delayed_unstable)
    assert not exact3_d and rho3_d > 1.0

    lvls4_safe = [
        LoopLevel(a=0.7, b=1.0),
        LoopLevel(a=1.0, g=0.15, m=2, d=0),
        LoopLevel(a=1.0, g=0.20, m=2, d=0),
        LoopLevel(a=1.0, g=0.20, m=2, d=0),
    ]
    exact4, rho4 = check_exact_stability(lvls4_safe)
    assert exact4 and rho4 < 1.0

    lvls4_delayed_unstable = [
        LoopLevel(a=0.7, b=1.0),
        LoopLevel(a=1.0, g=0.22, m=2, d=2),
        LoopLevel(a=1.0, g=0.30, m=2, d=2),
        LoopLevel(a=1.0, g=0.30, m=2, d=0),
    ]
    exact4_d, rho4_d = check_exact_stability(lvls4_delayed_unstable)
    assert not exact4_d and rho4_d > 1.0

def test_saturation_boundedness_and_limit_cycle():
    a0, b0 = 0.8, 1.0
    g_crit = (1.0 - a0) / b0

    lvls_sat_stable = [
        LoopLevel(a=a0, b=b0),
        LoopLevel(a=1.0, g=0.8 * g_crit, m=4, d=0, sat=0.5),
    ]
    res_s = simulate_hierarchy(lvls_sat_stable, steps=600, x0=2.0)
    assert res_s["bounded"]
    assert res_s["converged"]

    lvls_sat_over = [
        LoopLevel(a=a0, b=b0),
        LoopLevel(a=1.0, g=1.4 * g_crit, m=4, d=0, sat=0.5),
    ]
    res_u = simulate_hierarchy(lvls_sat_over, steps=600, x0=2.0)
    assert res_u["bounded"]
    assert not res_u["converged"]
