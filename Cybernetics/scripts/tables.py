"""Tables and headline numbers of our own texts, rebuilt from the committed results (used by repo.py).

A table lives between ``<!-- table:NAME -->`` and ``<!-- /table -->`` and is rewritten by ``repo.py build``. A claim
is a piece of a sentence with its numbers filled in from the results; ``repo.py check`` fails when the text does
not contain it. No experiment is rerun here, except the budget simulations, which take milliseconds.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from cybernetics import budget
from cybernetics.regulator import PaceRegulator, RegLimits

ROOT = Path(__file__).resolve().parent.parent
TABLE = re.compile(r"(<!-- table:([\w-]+) -->\n)(.*?)(<!-- /table -->)", re.S)
FILES = ("notes/rapid.md", "notes/model-collapse.md", "notes/model-collapse-rare-ngram.md", "notes/forecasting.md",
         "loops/pace-regulator.md", "theory/applied-cybernetics/applied-cybernetics.md")
EXPECTED = {"rapid", "collapse", "rare-modes", "trigram", "controller", "forecast-scores", "forecast-cover",
            "forecast-loop", "lr-sweep", "pace"}


def load(name: str, base: str = "algorithms/cybernetics/results") -> dict:
    return json.loads((ROOT / base / f"{name}.json").read_text(encoding="utf-8"))


def paper(name: str) -> dict:
    return load(name, "theory/applied-cybernetics/results")


def markdown(head: list[str], rows: list[list[str]]) -> str:
    return "\n".join("| " + " | ".join(r) + " |" for r in [head, ["---"] * len(head), *rows])


def rapid() -> str:
    names = {"RAPID  U V I / (C R)": "U·V·I / (C·R)", "U V / C": "U·V / C", "V / C": "V / C", "random": "random order"}
    return markdown(["Rule", "Delay cost against the linear order", "Plans improved"],
                    [[names[k], f"{r['cost']:.3f}", f"{100 * r['better']:.3g} %"] for k, r in load("rapid").items()])


def collapse() -> str:
    return markdown(["n", "real per generation", "p", "formula", "simulated mean ± s.e.", "median",
                     "5–95 % of chains"],
                    [[str(r["n"]), str(r["real"]), f"{r['real'] / r['n']:.2f}", f"{r['formula']:.4f}",
                      f"{r['mean']:.4f} ± {r['se']:.4f}", f"{r['median']:.4f}", f"{r['q05']:.3f}–{r['q95']:.3f}"]
                     for r in load("collapse")["rows"]])


def rare_modes() -> str:
    return markdown(["p", "survival (mean ± sd)", "share of the ceiling"],
                    [[f"{float(p):.2f}", f"{r['sim_mean']:.3f} ± {r['sim_std']:.3f}", f"{r['of_ceiling']:.2f}"]
                     for p, r in load("collapse_rare_ngram")["rare"].items()])


def loss(r: dict) -> str:
    return f"{r['ce_final_mean']:.3f} ± {r['ce_final_std']:.3f}"


def trigram() -> str:
    return markdown(["p", "ce gen 0", "ce gen 10 (bits/char)"],
                    [[f"{float(p):.2f}", f"{r['ce0_mean']:.3f}", loss(r)]
                     for p, r in load("collapse_rare_ngram")["ngram"].items()])


def controller() -> str:
    d = load("collapse_rare_ngram")
    const = d["constant_20_generations"]
    return markdown(["Run", "ce gen 20 (bits/char)"],
                    [["p = 0", loss(const["0.0"])], ["controller, target 0.45", loss(d["controller"])],
                     ["constant p = 0.5", loss(const["0.5"])]])


def forecast_scores() -> str:
    d = load("forecast")
    cols = {"Nile": "nile", "Usage, development": "usage, development, all",
            "Development, active": "usage, development, active, below 0.89", "Usage, held out": "usage, held out, all",
            "Held out, active": "usage, held out, active, below 0.89"}
    rungs = {"persistence": "Persistence: nothing more flows", "climatology": "Climatology",
             "EWMA": "EWMA mean and variance", "Bayes (gamma-Poisson)": "Bayes: gamma-Poisson with forgetting",
             "Kalman (rate drifts)": "Kalman, rate drifts", "Kalman (rate reverts)": "Kalman, rate reverts to its mean",
             "HMM (3 regimes)": "Hidden Markov model, 3 regimes", "particle filter": "Particle filter, log rate wanders",
             "quantile regression": "Quantile regression",
             "quantile regression + conformal": "Quantile regression + calibration loop",
             "HMM + conformal": "Hidden Markov model + calibration loop"}
    best = {c: min(r["relative"] for r in d[key].values()) for c, key in cols.items()}

    def cell(rung: str, col: str) -> str:
        v = d[cols[col]][rung]["relative"]
        text = "1" if rung == "climatology" else f"{v:.2f}"
        return f"**{text}**" if v == best[col] else text

    return markdown(["Rung", *cols], [[label, *(cell(r, c) for c in cols)] for r, label in rungs.items()])


def forecast_cover() -> str:
    d = load("forecast")["usage, held out, all"]
    rungs = {"EWMA": "EWMA", "Bayes (gamma-Poisson)": "Bayes", "Kalman (rate drifts)": "Kalman, rate drifts",
             "HMM (3 regimes)": "Hidden Markov model", "quantile regression": "Quantile regression",
             "quantile regression + conformal": "Quantile regression + calibration loop"}
    steps = {"5 min": "1", "15 min": "3", "30 min": "6", "60 min": "12", "120 min": "24"}
    return markdown(["Rung", *steps],
                    [[label, *(f"{d[r][h]['cover80']:.2f}" for h in steps.values())] for r, label in rungs.items()])


def forecast_loop() -> str:
    d = load("forecast")["closed loop"]
    kinds = {"as estimated": "As estimated", "3x the estimate": "3× the estimate",
             "drifts 0.5x to 3x": "Drifts from 0.5× to 3×", "bursts, mean 1x": "Bursts, mean 1×",
             "bursts, mean 2x": "Bursts, mean 2×"}
    caps = {"constant": "Constant", "learned mean": "Learned mean", "learned 95 % quantile": "Learned 95 % quantile",
            "quantile + calibration loop": "Quantile + calibration loop"}
    return markdown(["True burn", *caps.values()],
                    [[label, *(f"{d[k][c]['over']:.2f} / {d[k][c]['used']:.2f}" for c in caps)]
                     for k, label in kinds.items()])


def pct(x: float) -> str:
    return f"{100 * x:.3g} %"


def lr_sweep() -> str:
    rows = []
    for name, r in paper("lr_seed_sweep")["rules"].items():
        label = "bold driver" if name == "bold-driver" else "hypergradient, $\\beta = " + name.removeprefix("beta=") + "$"
        rows.append([label, pct(r["missed_target"]), f"{r['median_iterations_when_reached']:.0f}",
                     pct(r["late_gain_within_10pct_of_edge"]), f"{r['median_peak_gain_over_edge']:.1f}"])
    return markdown(["Rule", "Missed the target", "Median iterations when reached", "Late $\\eta$ within 10 % of the edge",
                     "Median peak $\\eta$ / edge"], rows)


def hours_to_90(c: budget.Consts, burn: float = budget.Consts.b5, lim: RegLimits | None = None, phase: float = 0) -> int:
    """Whole hours until 90 % of the week is spent; ``lim`` adds the pace regulator."""
    reg = PaceRegulator(c.ratio, lim, phase=phase) if lim else None
    return int(next(t for t, _, u7, _ in budget.simulate(lambda _: burn, c=c, regulator=reg) if u7 >= 0.9))


AUTOPILOT = budget.Consts(b5=0.0054, spawn5=0.88, pause5=0.97)
PACE = {"without": None, "as built": RegLimits(), "no freeze": RegLimits(max_reversals=10**6),
        "start at 0": RegLimits(start_level=0), "fixed target": RegLimits(fixed_target=True)}


def pace() -> str:
    c, b = budget.Consts(), budget.Consts.b5
    rows = {"Planner defaults": (c, b), "… true burn × 0.5": (c, b / 2), "… true burn × 2": (c, 2 * b),
            "… ratio 0.1": (budget.Consts(ratio=0.1), b), "Autopilot constants": (AUTOPILOT, b)}
    return markdown(["Setting", "No regulator", "As built", "Never freezes", "Starts at level 0", "Fixed target per window"],
                    [[label, *(f"{hours_to_90(*r, lim)} h" for lim in PACE.values())] for label, r in rows.items()])


def render(name: str) -> str:
    return globals()[name.replace("-", "_")]()


def with_tables(path: str) -> str:
    text = (ROOT / path).read_text(encoding="utf-8")
    return TABLE.sub(lambda m: f"{m[1]}{render(m[2]) if m[2] in EXPECTED else m[3]}\n{m[4]}", text)


def claims() -> list[tuple[str, str]]:
    home = paper("homeostat_robustness")["variants"]["ultrastable"]
    first, second = home["stable_after_change"]
    rare = load("collapse_rare_ngram")
    of = {p: f"{100 * r['of_ceiling']:.0f}" for p, r in rare["rare"].items()}
    sweep = paper("lr_seed_sweep")
    default = budget.Consts()
    linear, tenth = hours_to_90(default), hours_to_90(budget.Consts(ratio=0.1))
    built, thawed, idle, fixed = (hours_to_90(default, lim=PACE[k]) for k in PACE if k != "without")
    auto, auto_built = hours_to_90(AUTOPILOT), hours_to_90(AUTOPILOT, lim=RegLimits())
    shifted = hours_to_90(AUTOPILOT, lim=RegLimits(), phase=15)
    p = "theory/applied-cybernetics/applied-cybernetics.md"
    checks = sum(len(paper(f.stem)["checks"]) for f in (ROOT / "theory/applied-cybernetics/results").glob("*.json"))
    return [
        ("README.md", f"after about {50 * (first + second):.0f} % of environment changes (200 seeds)"),
        ("README.md", f"spends 90 % of the weekly allowance in {linear} hours"),
        ("README.md", f"moves that to {built} hours, and a fixed target per window to {fixed}"),
        ("README.md", f"**RAPID beats a linear plan** by {100 * (1 - load('rapid')['RAPID  U V I / (C R)']['cost']):.0f} %"),
        ("loops/budget-planner.md", f"gone after {linear} hours; with the ratio at 0.1 it is {tenth} hours"),
        ("loops/budget-planner.md", f"stretches the {linear} hours to {built}"),
        ("loops/pace-regulator.md", f"from {linear} to {built} hours; with the autopilot's own constants from {auto} to {auto_built}"),
        ("loops/pace-regulator.md", f"minutes later gives {shifted} instead of {auto_built} hours"),
        ("notes/model-collapse-rare-ngram.md", f"**{rare['rare_ceiling']:.3f}**"),
        ("notes/model-collapse-rare-ngram.md", f"About 20% real data keeps {of['0.2']}% of what is attainable"),
        ("notes/model-collapse-rare-ngram.md", f"settles at p ≈ {rare['controller']['p_second_half_mean']:.2f}"),
        ("notes/model-collapse.md", f"20 % real data keeps about {of['0.2']} % of the rare modes"),
        ("notes/model-collapse.md", f"none keeps about {of['0.0']} %"),
        (p, f"after {pct(first)} of the first changes and {pct(second)} of the second ones"),
        (p, f"after both in {pct(home['stable_after_both'])} of the runs"),
        (p, f"90 % of the weekly allowance is gone after {linear} hours"),
        (p, f"after {built} hours instead of {linear}"),
        (p, f"without the freeze it is {thawed} hours"),
        (p, f"a window that starts with no worker gives {idle} hours"),
        (p, f"it is {fixed} hours, close to the 151 of an even pace"),
        (p, f"Over {sweep['seeds']} random problems"),
        (p, f"with {checks} automated checks"),
        (p, f"all {checks} checks pass"),
    ]


def problems() -> list[str]:
    """Missing tables and wrong claims. repo.py itself compares the tables with the results, like every generated file."""
    bad = []
    seen = [m[2] for path in FILES for m in TABLE.finditer((ROOT / path).read_text(encoding="utf-8"))]
    if sorted(seen) != sorted(EXPECTED):
        bad.append(f"tables: expected each of {sorted(EXPECTED)} once, found {sorted(seen)}")
    for path, claim in claims():
        if claim not in " ".join((ROOT / path).read_text(encoding="utf-8").split()):
            bad.append(f"{path}: the results say \"{claim}\", the text does not")
    return bad
