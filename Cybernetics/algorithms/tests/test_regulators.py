"""The autopilot's own loops: budget planner, guard and RAPID order."""
import itertools

import numpy as np
import pytest
from cybernetics import budget, rapid
from cybernetics.regulator import (
    LADDER,
    PaceRegulator,
    RegLimits,
    RegState,
    Sample,
    regulate_step,
    speedrun_hours,
)

GOLDEN = [  # TestPlanGolden of Agentic-101 internal/budget/plan/plan_test.go at 5b41971
    (True, 0.51, 59, 0.19, 37.2, "MAX", 5, 0.54, 1.09),
    (False, 0.51, 59, 0.19, 37.2, "NORMAL", 1, 0.54, 1.09),
    (True, 0.30, 120, 0.92, 20, "LEAN", 0, 0.1, 0.2),
    (True, 0.90, 30, 0.50, 50, "PAUSE", 0, 0.25, 0.5),
    (True, 0.82, 30, 0.30, 50, "HIGH", 0, 0.35, 0.7),
    (True, 0.10, 200, 0.80, 100, "SLOW", 1, 0.05, 0.1),
    (True, 0.10, 200, 0.40, 60, "NORMAL", 4, 0.25, 0.5),
    (True, 0.0, -10, 0.40, 60, "NORMAL", 4, 0.25, 0.5),
]


@pytest.mark.parametrize("live,u5,m5,u7,h7,tier,agents,p,i", GOLDEN)
def test_plan_agrees_with_the_go_golden_cases(live, u5, m5, u7, h7, tier, agents, p, i):
    got = budget.plan(u5, m5, u7, h7, live=live)
    assert (got.tier, got.agents, round(got.pressure, 2), round(got.intensity, 2)) == (tier, agents, p, i)


def test_predictive_cap_holds_while_the_burn_estimate_is_honest():
    c = budget.Consts()
    for share in (0.3, 1.0):
        assert max(r[1] for r in budget.simulate(lambda t, s=share: s * c.b5)) <= c.pause5
    assert max(r[1] for r in budget.simulate(lambda t: 3 * c.b5)) > c.pause5


def test_agent_count_cannot_pace_the_week():
    rows = budget.simulate(lambda t: budget.Consts().b5)
    assert next(r[0] for r in rows if r[2] >= 0.9) < 48        # spent within two of seven days
    assert min(r[3] for r in rows if r[1] < 0.6 and r[2] < 0.9) >= 1


PREV = Sample(10000, 0.30, 0.5, 20, 200)
TOP = len(LADDER) - 1


def later(u5, h7, m5, at=PREV.at + 1800):
    return Sample(at, u5, 0.5, h7, m5)


@pytest.mark.parametrize("level,reversals,s,running,want", [  # TestRegulateStep of Agentic regulate_test.go at 71cf570
    (1, 0, later(0.32, 20, 170), 1, 2),
    (1, 0, later(0.32, 100, 170), 1, 1),
    (3, 0, later(0.40, 100, 170), 2, 2),
    (3, 0, later(0.50, 20, 170), 2, 1),
    (2, 0, later(0.32, 20, 170), 0, 2),
    (3, 0, later(0.90, 20, 170), 2, 3),
    (1, 3, later(0.32, 20, 170), 1, 1),
    (1, 0, later(0.31, 20, 195, PREV.at + 300), 1, 1),
    (4, 0, later(0.05, 20, 290), 3, 1),
    (3, 0, later(0.20, 20, 170), 2, 3),
    (TOP, 0, later(0.32, 20, 170), 4, TOP),
])
def test_regulator_agrees_with_the_go_cases(level, reversals, s, running, want):
    st, why = regulate_step(RegState(level, PREV.window, PREV, 0, reversals), s, running, 0.1)
    assert st.level == want, why


def test_regulator_counts_reversals_and_obeys_the_worker_cap():
    st, _ = regulate_step(RegState(2, PREV.window, PREV, 1), later(0.40, 100, 170), 1, 0.1)
    assert (st.level, st.reversals, st.last_dir) == (1, 1, -1)
    one = RegLimits(max_workers=1)
    assert one.top == 2 and RegLimits().top == TOP
    for level in (2, 4):
        assert regulate_step(RegState(level, PREV.window, PREV), later(0.32, 20, 170), 1, 0.1, one)[0].level == 2


def test_regulator_replays_the_autopilot_log():
    st, noon = RegState(), 12 * 3600       # TestRegulateReplaysLog: 2026-12-26, seconds of the day
    for at, reset, u5, running, reason in [
        (noon + 3422, 60600, 0.92, 1, "first sample"), (noon + 3425, 60600, 0.92, 1, "too soon"),
        (noon + 5285, 60600, 0.95, 0, "past the spawn stop"), (noon + 14523, 60600, 0.98, 0, "past the spawn stop"),
        (noon + 16386, 60600, 0.98, 0, "past the spawn stop"), (noon + 18242, 78600, 0.25, 1, "new 5h window"),
    ]:
        st, why = regulate_step(st, Sample(at, u5, 0.67, 15, (reset - at) // 60), running, 0.1)
        assert st.level == 1 and why == reason


def test_speedrun_has_hysteresis_and_opens_the_ladder():
    lim = RegLimits()
    assert speedrun_hours(0.0, 0.0, 168, 300, 0.2, False, lim) == 0
    need = (0.985 - 0.5) / 0.2                      # 2.4 full windows
    hours = 5 * need / 0.95 / 0.8                   # which fill 80 % of what is left
    assert speedrun_hours(0.0, 0.5, hours, 300, 0.2, False, lim) == 0
    assert speedrun_hours(0.0, 0.5, hours, 300, 0.2, True, lim) == hours
    assert regulate_step(RegState(), PREV, 0, 0.2, speedrun=10)[0].level == TOP


def test_pace_regulator_slows_the_week_but_only_a_fixed_target_paces_it():
    def hour(**lim):
        reg = PaceRegulator(lim=RegLimits(**lim))
        rows = budget.simulate(lambda t: budget.Consts().b5, regulator=reg)
        return next(r[0] for r in rows if r[2] >= 0.9), reg

    built, reg = hour()
    assert 48 < built < 96                                     # better than 26 h, far from an even 151 h
    assert any(why == "frozen" and level == 1 for _, level, _, why in reg.trace)
    assert built < hour(max_reversals=99)[0] < 96              # the freeze is not the main cause
    assert 96 < hour(start_level=0)[0] < 144                   # the restart with a worker costs more than the freeze
    assert 144 < hour(fixed_target=True)[0] < 160


def test_guard_has_hysteresis():
    held, seen = False, []
    for u5 in (0.90, 0.97, 0.96, 0.60, 0.99, 0.70, 0.02, 0.90):
        action, held = budget.guard(u5, 0.5, held)
        seen.append(action)
    assert seen == ["run", "hold", "hold", "hold", "kill", "hold", "run", "run"]
    assert budget.guard(0.1, 0.993, False)[0] == "kill" and budget.guard(0.1, 0.985, False)[0] == "hold"


def test_schedule_respects_dependencies():
    rng = np.random.default_rng(0)
    for _ in range(50):
        tasks, done = rapid.random_plan(15, rng), set()
        for t in rapid.schedule(tasks):
            assert done.issuperset(t.deps)
            done.add(t.id)
        assert len(done) == len(tasks)
    with pytest.raises(ValueError):
        rapid.schedule([rapid.Task("a", ("b",)), rapid.Task("b", ("a",))])


def test_priority_counts_the_waiting_tasks():
    first = rapid.Task("first", value=4, stability=5, cost=2, rework=1)
    waiting = [rapid.Task(f"w{i}", ("first",)) for i in range(9)]
    assert rapid.priority(first, [first]) == 10
    assert rapid.priority(first, [first, *waiting[:2]]) == 30
    assert rapid.priority(first, [first, *waiting]) == 50       # U is capped at 5


def test_rapid_beats_the_linear_order_on_average():
    result = rapid.benchmark(200)
    mean, better = result["RAPID  U V I / (C R)"]
    assert mean < 0.9 and better > 0.9
    assert result["random"][0] == pytest.approx(1, abs=0.05)
    assert result["U V / C"][0] < mean                         # I and R add nothing on this cost


def test_rapid_is_a_heuristic_not_an_optimum():
    tasks = [rapid.Task("small", value=3, stability=1, cost=1), rapid.Task("big", value=5, stability=5, cost=5)]
    best = min(rapid.delay_cost(list(p)) for p in itertools.permutations(tasks))
    assert rapid.delay_cost(rapid.schedule(tasks)) > best
