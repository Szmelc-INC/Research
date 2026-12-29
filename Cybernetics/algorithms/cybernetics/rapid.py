"""RAPID: order the work as a graph, not a list. Priority = (U V I) / (C R) over the unblocked tasks."""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Task:
    """One node. All factors but the unblock power U are scored 1-5; U follows from the graph."""

    id: str
    deps: tuple[str, ...] = ()
    value: int = 3        # V: contribution to a runnable end-to-end result
    stability: int = 3    # I: how firmly it freezes an interface
    cost: int = 3         # C: context, time, tool calls
    rework: int = 3       # R: chance that it is thrown away later


def unblock_power(task: Task, tasks: Iterable[Task]) -> int:
    """U = 1 + the number of tasks that wait for this one, at most 5 (as in the autopilot)."""
    return min(5, 1 + sum(task.id in t.deps for t in tasks))


def priority(task: Task, tasks: Iterable[Task]) -> float:
    return unblock_power(task, tasks) * task.value * task.stability / (task.cost * task.rework)


def frontier(tasks: Iterable[Task], done: set[str]) -> list[Task]:
    """Tasks that are not done and whose dependencies all are."""
    return [t for t in tasks if t.id not in done and done.issuperset(t.deps)]


def schedule(tasks: list[Task], score: Callable[[Task, list[Task]], float] = priority) -> list[Task]:
    """Greedy order: always the best unblocked task, rescored after every completed one."""
    if len({t.id for t in tasks}) != len(tasks):
        raise ValueError("duplicate task id")
    done: set[str] = set()
    order: list[Task] = []
    while len(order) < len(tasks):
        ready = frontier(tasks, done)
        if not ready:
            raise ValueError("cycle or unknown dependency")
        left = [t for t in tasks if t.id not in done]
        best = max(ready, key=lambda t: score(t, left))
        order.append(best)
        done.add(best.id)
    return order


def delay_cost(order: list[Task]) -> int:
    """Sum of value x completion time. Lower means that value arrives earlier."""
    clock = total = 0
    for t in order:
        clock += t.cost
        total += t.value * clock
    return total


def random_plan(n: int, rng: np.random.Generator) -> list[Task]:
    """n tasks in a valid linear order, each with 0-2 earlier dependencies and random 1-5 factors."""
    tasks = []
    for i in range(n):
        k = min(i, int(rng.integers(0, 3)))
        deps = tuple(f"t{j}" for j in sorted(rng.choice(i, k, replace=False))) if k else ()
        tasks.append(Task(f"t{i}", deps, *map(int, rng.integers(1, 6, 4))))
    return tasks


def benchmark(plans: int = 500, n: int = 20, seed: int = 0) -> dict[str, tuple[float, float]]:
    """Delay cost relative to the linear order: (mean ratio, share of plans that got better) per rule."""
    rng = np.random.default_rng(seed)
    rules: dict[str, Callable[[Task, list[Task]], float]] = {
        "RAPID  U V I / (C R)": priority,
        "U V / C": lambda t, left: unblock_power(t, left) * t.value / t.cost,
        "V / C": lambda t, left: t.value / t.cost,
        "random": lambda t, left: float(rng.random()),
    }
    ratios: dict[str, list[float]] = {name: [] for name in rules}
    for _ in range(plans):
        tasks = random_plan(n, rng)
        for name, rule in rules.items():
            ratios[name].append(delay_cost(schedule(tasks, rule)) / delay_cost(tasks))
    return {name: (float(np.mean(r)), float(np.mean(np.array(r) < 1))) for name, r in ratios.items()}


if __name__ == "__main__":
    import json
    from pathlib import Path

    scores = benchmark()
    out = Path(__file__).resolve().parent / "results" / "rapid.json"
    out.write_text(json.dumps({k: {"cost": m, "better": b} for k, (m, b) in scores.items()}, indent=1) + "\n")
    for rule, (mean, better) in scores.items():
        print(f"{rule:22} delay cost {mean:.3f} of the linear order, better in {better:.1%} of plans")
