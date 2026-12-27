"""Model collapse: the closed forms against simulated chains, within their standard error."""
import pytest
from cybernetics import collapse


def z_score(sample, expected):
    return abs(sample.mean() - expected) / (sample.std(ddof=1) / len(sample) ** 0.5)


@pytest.mark.parametrize("n", [5, 20, 80])
def test_without_real_data_variance_decays_geometrically(n):
    runs = collapse.simulate(n, 0, n)
    for t in (1, n // 2, n):
        assert z_score(runs[t], (1 - 1 / n) ** t) < 4
        assert collapse.expected_variance(n, 0, n)[t] == pytest.approx((1 - 1 / n) ** t)


@pytest.mark.parametrize(("n", "real"), [(10, 1), (10, 5), (40, 1), (40, 4), (40, 40)])
def test_real_data_holds_the_variance_at_the_fixed_point(n, real):
    assert collapse.expected_variance(n, real, 60 * n)[-1] == pytest.approx(collapse.settled_variance(n, real))
    assert z_score(collapse.simulate(n, real, 8 * n)[-1], collapse.settled_variance(n, real)) < 4


def test_the_count_of_real_samples_matters_not_their_share():
    for real in (1, 2, 5, 20):
        assert collapse.settled_variance(10**6, real) == pytest.approx(real / (real + 0.5), abs=1e-4)
