"""The autopilot's own loops: budget planner, guard and RAPID order."""
import itertools

import numpy as np
import pytest
from cybernetics import budget, rapid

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
