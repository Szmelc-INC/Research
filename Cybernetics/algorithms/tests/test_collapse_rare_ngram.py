"""Rare modes and the trigram loop: the invariants that must hold, checked fast."""
import random

import pytest
from cybernetics import collapse_rare_ngram as crn


def test_zipf_weights_are_a_distribution():
    w = crn.zipf_weights(100)
    assert sum(w) == pytest.approx(1.0)
    assert w[0] > w[-1]


def test_rare_modes_survive_with_full_real_data_and_die_without():
    real = crn.rare_modes_survival(1.0, [1001, 1002], k=100, n=1000, generations=20)
    assert min(real) > 0.6
    synth = crn.rare_modes_survival(0.0, [1001, 1002], k=100, n=1000, generations=20)
    assert max(synth) < min(real)


def test_trigram_generates_in_alphabet_and_scores_finite():
    alphabet = sorted(set(crn.CORPUS) | set(crn.HOLDOUT))
    m = crn.TrigramModel(alphabet)
    m.train(crn.CORPUS[:500])
    text = m.generate(random.Random(1), 50)
    assert len(text) == 50 and set(text) <= set(alphabet)
    assert 0 < m.cross_entropy_bits(crn.HOLDOUT) < 8


def test_loop_with_real_data_does_not_drift_from_start():
    ng = crn.run_ngram([1.0], [1], gens=2, train_len=600)
    r = ng[1.0]
    assert r["ce_final_mean"] == pytest.approx(r["ce0_mean"])


def test_survival_ceiling_is_what_real_data_reach():
    real = crn.rare_modes_survival(1.0, range(200), generations=1)
    assert sum(real) / len(real) == pytest.approx(crn.survival_ceiling(), abs=0.015)
    assert crn.survival_ceiling() == pytest.approx(0.881, abs=0.001)


def test_collapse_raises_the_distinct_share():
    """The sign of the controller rests on this: pure self-training makes the text noisier, not more repetitive."""
    alphabet = sorted(set(crn.CORPUS) | set(crn.HOLDOUT))
    rng, text = random.Random(1), crn.CORPUS[:1500]
    shares = []
    for _ in range(8):
        m = crn.TrigramModel(alphabet)
        m.train(text)
        text = m.generate(rng, 1500)
        shares.append(crn.distinct_share(text))
    assert crn.distinct_share(crn.CORPUS[:1500]) < shares[0] < shares[-1] - 0.05


def test_controller_adds_real_data_when_the_share_is_above_target():
    up = crn.run_controller([1], gens=2, target=0.0, train_len=600)["p_track"][0]
    down = crn.run_controller([1], gens=2, target=1.0, train_len=600)["p_track"][0]
    assert up[0] < up[1] and down[1] == 0
