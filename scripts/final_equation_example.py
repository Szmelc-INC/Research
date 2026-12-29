#!/usr/bin/env python3
"""Worked example and claim checks for Mathematics/Final-Equation/FINAL-EQUATION.md.

    python3 -I scripts/final_equation_example.py           print the results
    python3 -I scripts/final_equation_example.py --write   refresh the results block in FINAL-EQUATION.md
    python3 -I scripts/final_equation_example.py --check   fail if that block is stale or a claim does not hold
    python3 -I scripts/final_equation_example.py --manifest  refresh the md5 rows of FINAL-EQUATION.md and .tex

Part A solves the operative Final Equation on the catalogue's surrogate environment (its section 3.1) by
enumerating every plan. Part B computes each catalogue claim that the document calls right or wrong.
Needs numpy. The equations shared with the Cybernetics library are imported from there, not copied.
"""
from __future__ import annotations

import hashlib
import math
import sys
from functools import lru_cache
from itertools import product
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Cybernetics" / "algorithms"))
from cybernetics import final_equation as fe  # noqa: E402

DOC = ROOT / "Mathematics" / "Final-Equation" / "FINAL-EQUATION.md"
BEGIN, END = "<!-- results:begin -->", "<!-- results:end -->"

ACTIONS = ("BUILD_TOOL", "SHIP_CORE", "MONETIZE", "CONSOLIDATE", "QUICK_HACK")
S0 = np.array([1.0, 5.0, 2.0, 1.0, 0.5, 0.2])

# Illustrative parameters: the catalogue names these weights but gives no values (except LAM and C_DEBT).
H = 6                    # planning horizon
LAM = 0.5                # acceleration weight, value of the reference implementation
BETA, RHO_D, CHI = 0.10, 0.50, 1.00   # weights of option value, debt service, uncertainty in Eq. 11
UNCERTAINTY = 0.10       # U_t, held constant
C_EXPLORE = 0.50         # exploration cost in Eq. 19
IMPATIENCE = 0.02        # rho in iota = rho + g*
P_WIN, ODDS, STAKE = 0.6, 1.0, 0.15   # the repeated bet behind the Kelly bound
VARPI, THETA, OMEGA, DELTA_COMMIT = 0.10, 0.10, 0.10, 0.05
Q_MIN, ALPHA_AUDIT = 1.0, 0.05
PAYOFF = np.array([1.0, 0.5, 0.2, 0.0])
ENTROPY_TARGETS = np.linspace(1.2, 0.9, H + 1)
P_F, P_R = np.array([0.7, 0.2, 0.1]), np.array([0.2, 0.3, 0.5])

CLAIMS: list[tuple[str, bool]] = []


def claim(text: str, holds: bool) -> str:
    """Record a statement of the document; ``--check`` fails if one stops being true."""
    CLAIMS.append((text, bool(holds)))
    return f"- {text}" if holds else f"- **DOES NOT HOLD:** {text}"


# ------------------------------------------------------------------ environment ----
def step(s: np.ndarray, action: int) -> np.ndarray | None:
    """Catalogue section 3.1, in double precision. None = not enough resources for the action."""
    cap, res, qual, vel, reach, debt = s
    friction = 1 + 0.65 * debt
    leverage = (1 + 0.75 * cap) * (1 + 0.65 * vel) / friction
    if res < (1.8, 1.1, 0.4, 0.8, 0.2)[action]:
        return None
    if action == 0:
        res -= 1.8
        cap += 1.40 * (1 + 0.15 * qual)
        vel += 0.80 * (1 + 0.20 * cap)
        debt += 0.30
    elif action == 1:
        res -= 1.1
        reach += leverage
        cap += 0.25 * leverage
        debt += 0.55 / (1 + 0.25 * qual)
    elif action == 2:
        res += -0.4 + 1.45 * reach * (1 + 0.30 * qual) * (1 + 0.20 * cap) / friction
        debt += 0.20
    elif action == 3:
        res -= 0.8
        debt = max(0.0, debt * 0.22 - 0.35)
        qual += 1.10 * (1 + 0.15 * cap)
    else:
        res += -0.2 + 1.50
        reach += 2.20
        vel += 0.40
        debt += 1.35
        qual = max(0.1, qual - 0.50)
    return np.array([cap, res, qual, vel, reach, debt])


def debt_service(s: np.ndarray) -> float:
    return fe.C_DEBT * s[fe.DEBT]


def option_value(s: np.ndarray) -> float:
    """Eq. 19 with a one-step reachable set, on Phi instead of Phi-tilde (Eqs. 11 and 19 are circular)."""
    nxt = [step(s, a) for a in range(len(ACTIONS))]
    gains = [fe.potential(n) - fe.potential(s) - C_EXPLORE for n in nxt if n is not None]
    return max([0.0, *gains])


def extended_potential(s: np.ndarray) -> float:
    """Eq. 11; the hack penalty is 0 because no metric is farmed here."""
    return _extended_potential(tuple(s))


@lru_cache(maxsize=None)
def _extended_potential(state: tuple[float, ...]) -> float:
    s = np.array(state)
    return fe.potential(s) + BETA * option_value(s) - RHO_D * debt_service(s) - CHI * UNCERTAINTY


def admissible(s: np.ndarray) -> bool:
    """The pointwise constraints: Phi-tilde > 0, debt below its cliff (Eq. 7), quality above its floor."""
    return extended_potential(s) > 0 and s[fe.DEBT] <= fe.debt_cliff(s) and s[fe.QUAL] >= Q_MIN


# --------------------------------------------------------------------- planning ----
class Planner:
    """Exhaustive dynamic programming over all plans of length H.

    ``core`` is "operative" (r + lam * (r_t - r_{t-1})) or "printed" (r + lam * r^2, Eq. 112 as printed).
    The borrowing charge iota * B_t is additive: summed over t it charges the debt service of step k k times.
    """

    def __init__(self, gamma: float, iota: float, core: str = "operative"):
        self.gamma, self.iota, self.core = gamma, iota, core
        self.leaves = 0

    def gain(self, t: int, s: np.ndarray, n: np.ndarray, prev: float | None) -> tuple[float, float]:
        r = math.log(extended_potential(n) / extended_potential(s))
        extra = r**2 if self.core == "printed" else (0.0 if prev is None else r - prev)
        charge = self.iota * (t + 1) * self.gamma ** (t + 1) * debt_service(n)
        return self.gamma**t * (r + LAM * extra) - charge, r

    def solve(self, s: np.ndarray, t: int = 0, prev: float | None = None) -> tuple[float, tuple[int, ...]]:
        if t == H:
            self.leaves += 1
            return 0.0, ()
        best: tuple[float, tuple[int, ...]] = (-math.inf, ())
        for a in range(len(ACTIONS)):
            n = step(s, a)
            if n is None or not admissible(n):
                continue
            g, r = self.gain(t, s, n, prev)
            tail, plan = self.solve(n, t + 1, r)
            best = max(best, (g + tail, (a, *plan)))
        return best

    def trace(self, plan: tuple[int, ...]) -> list[dict]:
        rows, s, prev = [], S0, None
        for t, a in enumerate(plan):
            value, _ = self.solve(s, t, prev)
            n = step(s, a)
            g, r = self.gain(t, s, n, prev)
            tail, _ = self.solve(n, t + 1, r)
            rows.append({"t": t, "a": a, "s": n, "r": r, "dr": None if prev is None else r - prev,
                         "gain": g, "dev": value - g - tail})
            s, prev = n, r
        return rows


def greedy_plan() -> tuple[tuple[int, ...], np.ndarray]:
    """First-order baseline: always take the largest immediate gain of the potential. Returns plan and end state."""
    s, plan = S0, []
    for _ in range(H):
        options = [(extended_potential(n), a, n) for a in range(len(ACTIONS))
                   if (n := step(s, a)) is not None and admissible(n)]
        if not options:
            break                                    # dead end: no admissible action is left
        _, a, s = max(options, key=lambda o: o[0])
        plan.append(a)
    return tuple(plan), s


def names(plan: tuple[int, ...]) -> str:
    return " → ".join(ACTIONS[a] for a in plan)


def part_a() -> list[str]:
    f_star = fe.kelly(P_WIN, ODDS)
    g_star = fe.growth_rate(f_star, P_WIN, ODDS)
    iota = IMPATIENCE + g_star
    gamma = 1 / (1 + iota)
    out = ["### A. The equation solved on the surrogate environment", ""]
    out += [f"Rates: f* = {f_star:.4f}, g* = {g_star:.6f}, ι = ρ + g* = {iota:.6f}, γ = 1/(1 + ι) = {gamma:.6f}.",
            f"Start: s₀ = {tuple(float(x) for x in S0)}, Φ(s₀) = {fe.potential(S0):.4f}, "
            f"Φ̃(s₀) = {extended_potential(S0):.4f}, debt cliff s* = {fe.debt_cliff(S0):.3f}.", ""]

    planner = Planner(gamma, iota)
    _, plan = planner.solve(S0)
    admissible_plans = planner.leaves
    rows = planner.trace(plan)
    out += [f"Of {len(ACTIONS)}^{H} = {len(ACTIONS) ** H} plans, {admissible_plans} are admissible. The maximiser is "
            f"**{names(plan)}**.", "",
            "| t | action | cap | res | qual | vel | reach | debt | Φ̃ after | r | Δr | D_dev |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for w in rows:
        out.append(f"| {w['t']} | {ACTIONS[w['a']]} | " + " | ".join(f"{x:.3f}" for x in w["s"])
                   + f" | {extended_potential(w['s']):.3f} | {w['r']:.4f} | "
                   + ("–" if w["dr"] is None else f"{w['dr']:+.4f}") + f" | {abs(w['dev']):.4f} |")

    def terms(p: tuple[int, ...]) -> dict[str, float]:
        tr = planner.trace(p)
        disc = [gamma ** w["t"] for w in tr]
        temps, kls = [], []
        for target in ENTROPY_TARGETS:                          # Eq. 86, then Eq. 88 with a uniform reference
            temp, entropy = fe.regulate_temperature(PAYOFF, float(target), steps=4000)
            temps.append(temp)
            kls.append(math.log(len(PAYOFF)) - entropy)
        free = [t * k for t, k in zip(temps, kls)]
        return {
            "log growth Σγᵗ r": sum(d * w["r"] for d, w in zip(disc, tr)),
            "acceleration λ Σγᵗ Δr": LAM * sum(d * (w["dr"] or 0.0) for d, w in zip(disc, tr)),
            "borrowing charge −Σγᵗ ι B": -sum(iota * (w["t"] + 1) * gamma ** (w["t"] + 1) * debt_service(w["s"])
                                              for w in tr),
            "free-energy flow ϖ Σγᵗ ΔF": VARPI * sum(d * (b - a) for d, a, b in zip(disc, free, free[1:])),
            "commitment Θ Σγᵗ (δ − D_dev)": THETA * sum(d * (DELTA_COMMIT - w["dev"]) for d, w in zip(disc, tr)),
            "audit −ω (ln W)⁺": 0.0 - OMEGA * max(0.0, math.log(audit_wealth())),
        }

    def audit_wealth() -> float:
        sigma, mean = np.log(P_F / P_R), float(P_F @ np.log(P_F / P_R))
        temp, _ = fe.regulate_temperature(PAYOFF, 1.0)
        support = temp * (sigma - mean)
        bound = float(np.abs(support).max())
        draws = np.random.default_rng(7).choice(3, size=H, p=P_F)
        return float(fe.e_process(support[draws], 0.5 / bound, bound)[-1])

    best_terms = terms(plan)
    out += ["", "| term of the objective | value |", "|---|---|"]
    out += [f"| {k} | {v:+.4f} |" for k, v in best_terms.items()]
    out += [f"| **J** | **{sum(best_terms.values()):+.4f}** |", ""]

    greedy, end = greedy_plan()
    end_best, end_greedy = extended_potential(rows[-1]["s"]), extended_potential(end)
    stuck = f" and has no admissible action left after step {len(greedy)}" if len(greedy) < H else ""
    out.append(claim(f"Planning beats the one-step greedy rule here: final Φ̃ = {end_best:.2f}. Greedy ({names(greedy)}) "
                     f"reaches {end_greedy:.2f}{stuck}.", end_best > end_greedy))
    out.append(claim("The maximiser is time-consistent: D_dev = 0 at every step, as Bellman's principle demands.",
                     max(abs(w["dev"]) for w in rows) < 1e-9))
    worst = max(w["s"][fe.DEBT] / fe.debt_cliff(w["s"]) for w in rows)
    out.append(claim(f"Pointwise constraints hold: Φ̃ > 0, quality ≥ {Q_MIN:g}, debt at most {100 * worst:.1f} % of its cliff.",
                     all(admissible(w["s"]) for w in rows)))
    out.append(claim(f"Kelly bound holds: stake {STAKE} ≤ f* = {f_star:.2f}.", STAKE <= f_star))
    wealth = audit_wealth()
    out.append(claim(f"Audit stays silent on this honest trace: W = {wealth:.4f} < 1/α = {1 / ALPHA_AUDIT:.0f}.",
                     wealth < 1 / ALPHA_AUDIT))
    floor = max(fe.regulate_temperature(PAYOFF, float(x), steps=4000)[0] for x in ENTROPY_TARGETS) * math.log(2)
    out.append(claim(f"Landauer floor holds: erasing one unrecorded fair bit costs at most T ln 2 = {floor:.4f}, and CONSOLIDATE "
                     "spends 0.8 of the resource.", floor <= 0.8))
    eta = fe.control_parameter(rows[-1]["s"][fe.DEBT])
    out.append(claim(f"Growth beats friction at the end state: η = {eta:.3f} > 1.", eta > 1))
    _, printed = Planner(gamma, iota, "printed").solve(S0)
    out.append(claim(f"The printed core (λr² instead of λΔr) picks "
                     + ("the same plan here; the two forms differ under risk, see B." if printed == plan
                        else f"another plan: {names(printed)}."), True))
    return out + [""]


# ----------------------------------------------------------------- claim checks ----
def wolfram_code(rule) -> int:
    return sum(int(bool(rule(a, b, c))) << (4 * a + 2 * b + c) for a, b, c in product((0, 1), repeat=3))


def part_b() -> list[str]:
    out = ["### B. The v1–v7 core: where a repair was needed", ""]

    # acceleration term under risk
    def score(f: float, lam: float) -> float:
        up, down = math.log1p(f * ODDS), math.log1p(-f)
        return P_WIN * (up + lam * up**2) + (1 - P_WIN) * (down + lam * down**2)

    near = [score(1 - 10.0**-k, 0.25) for k in (3, 9, 15)]
    out.append(claim(f"Eq. 108/112, λr²: for a bet with p = {P_WIN} at even odds and λ = 0.25 the Kelly stake f* = 0.20 scores "
                     f"{score(0.2, 0.25):.4f}, but stakes of 1 − 10⁻³, 1 − 10⁻⁹, 1 − 10⁻¹⁵ score {near[0]:.2f}, {near[1]:.2f}, {near[2]:.2f}. "
                     "The square of a loss outgrows the loss, so without the Kelly bound the printed core is maximised by ruin.",
                     score(0.2, 0.25) < near[0] < near[1] < near[2]))
    r = -0.5
    out.append(claim(f"The same term can reward a loss: r = {r}, λ = 3 scores {r + 3 * r * r:+.2f}.", r + 3 * r * r > 0))
    rng = np.random.default_rng(3)
    seq, gam = rng.normal(0.03, 0.2, 13), 0.96
    left, right = fe.by_parts(seq, gam)
    out.append(claim(f"λΔr does not: by Eq. 6 it is a boundary term plus (1 − γ) times growth ({left:.6f} = {right:.6f} on a "
                     "random path), and for independent identical bets its mean is 0, so f* is unchanged.",
                     abs(left - right) < 1e-12))

    # fixed point
    ends = []
    for x in (0.0, 4.0):
        for _ in range(4000):
            x = fe.reflexive_map(x, 0.9, 2.0)
        ends.append(x)
    out.append(claim(f"Eq. 28: ε = 0.9 < 1 with leverage L = 2 ends at {ends[0]:.4f} or {ends[1]:.4f} depending on the start; "
                     "the bound needed is L·ε < 1.", abs(ends[0] - ends[1]) > 1))
    ends = []
    for x in (0.0, 4.0):
        for _ in range(4000):
            x = fe.reflexive_map(x, 0.45, 2.0)
        ends.append(x)
    out.append(claim(f"With L·ε = 0.9 both starts end at {ends[0]:.4f}.", abs(ends[0] - ends[1]) < 1e-6))

    # spectral radius
    m = np.array([[0.0, 2.0], [0.0, 0.0]])
    growth = fe.lyapunov_exponent([m, m.T], 2000)
    out.append(claim(f"Eq. 95, λ_L = ln ρ(M_t): two alternating matrices with ρ = 0 each still grow at λ_L = {growth:.4f} (ln 2 = {math.log(2):.4f}).",
                     abs(growth - math.log(2)) < 1e-3 and max(abs(np.linalg.eigvals(m))) == 0))

    # Landau
    curvature = [fe.landau_curvature(fe.landau_minimum(e), e) for e in (1.05, 1.2, 2.0, 10.0)]
    out.append(claim("Eq. 95, spinodal: the curvature on the grown branch at η = 1.05, 1.2, 2, 10 is "
                     + ", ".join(f"{c:.2f}" for c in curvature) + ", never 0, so the printed functional gives no η_safe.",
                     min(curvature) > 0))

    # audit
    sigma = np.log(P_F / P_R)
    total, honest = fe.entropy_production(P_F, P_R)
    out.append(claim(f"Eq. 89 holds for the per-trajectory σ: mean Σ = {total:.4f} nats, ⟨e^−σ⟩ = {honest:.4f}. Put the mean Σ "
                     f"in the exponent, as printed, and it is {math.exp(-total):.4f}, not 1.",
                     abs(honest - 1) < 1e-12 and math.exp(-total) < 0.99))
    draws = np.random.default_rng(11).choice(3, size=(20000, 400), p=P_F)
    rates = {}
    for name, support in (("raw", sigma), ("centred", sigma - total)):
        bound = float(np.abs(support).max())
        wealth = fe.e_process(support[draws], 0.5 / bound, bound)
        rates[name] = float((wealth.max(axis=1) >= 1 / ALPHA_AUDIT).mean())
    out.append(claim(f"Eq. 90 on 20 000 honest traces of 400 steps, α = {ALPHA_AUDIT}: the raw residual raises a false alarm in "
                     f"{100 * rates['raw']:.1f} % of them, the residual minus its expected value in {100 * rates['centred']:.2f} %.",
                     rates["raw"] > 0.9 and rates["centred"] <= ALPHA_AUDIT))

    out += ["", "### C. The v8–v12 layers", ""]
    rules = {
        30: lambda a, b, c: a ^ (b | c),
        90: lambda a, b, c: a ^ c,
        100: lambda a, b, c: 1 - (a ^ b ^ c),
        110: lambda a, b, c: (a & (1 - b)) | (b & c) | ((1 - a) & b),
        119: lambda a, b, c: 1 - (a & b & c),
    }
    codes = {k: wolfram_code(f) for k, f in rules.items()}
    out.append(claim("Eq. 115: the printed formulas have the Wolfram codes "
                     + ", ".join(f"{k} → {v}" for k, v in codes.items())
                     + f". Rule 110 itself is (b ∨ c) ∧ ¬(a ∧ b ∧ c), code {wolfram_code(lambda a, b, c: (b | c) & (1 - (a & b & c)))}.",
                     codes[30] == 30 and codes[90] == 90 and all(codes[k] != k for k in (100, 110, 119))
                     and wolfram_code(lambda a, b, c: (b | c) & (1 - (a & b & c))) == 110))

    rng = np.random.default_rng(5)
    a = rng.normal(size=(4, 4)) + 1j * rng.normal(size=(4, 4))
    rho = a @ a.conj().T
    rho /= np.trace(rho).real
    u, _ = np.linalg.qr(rng.normal(size=(4, 4)) + 1j * rng.normal(size=(4, 4)))
    q0, q1 = (float(np.trace(x @ x).real) - 0.25 for x in (rho, u @ rho @ u.conj().T))
    out.append(claim(f"Eqs. 123–124: the coherence term Q is unchanged by the unitary evolution it is paired with "
                     f"({q0:.6f} before, {q1:.6f} after a random unitary), so along the dynamics it is a constant.", abs(q0 - q1) < 1e-12))

    b1, b2 = (d / 1.0 / (1 - 0.5) for d in (10.0, 1.0))
    out.append(claim(f"Eq. 132: with checking cost 1 and gap 0.5, B_verify falls from {b1:.0f} to {b2:.0f} when discovery gets ten "
                     "times cheaper. The text says that this makes the bottleneck worse.", b2 < b1))

    cover = [sum((1e-3 * 2.0 ** -n) ** s for n in range(1, 4000)) for s in (0.5, 0.1)]
    finer = [sum((1e-9 * 2.0 ** -n) ** s for n in range(1, 4000)) for s in (0.5, 0.1)]
    sieve = np.ones(2**22 + 1, dtype=bool)
    sieve[:2] = False
    for i in range(2, 2**11 + 1):
        if sieve[i]:
            sieve[i * i::i] = False
    primes = np.flatnonzero(sieve)
    boxes = [len(np.unique(primes // 2**k)) for k in range(1, 11)]
    slope = -float(np.polyfit(np.arange(1, 11), np.log2(boxes), 1)[0])
    out.append(claim(f"C35 (Eq. 204) cannot hold. Covering the n-th prime by an interval of length ε·2⁻ⁿ gives the sums Σ|I|^s = "
                     f"{cover[0]:.4f}, {cover[1]:.4f} for s = 0.5, 0.1 at ε = 10⁻³ and {finer[0]:.6f}, {finer[1]:.4f} at ε = 10⁻⁹; they go "
                     f"to 0 for every s > 0, so dim_H(ℙ) = 0. Box counting on the primes below 2²² gives a slope of {slope:.3f}, "
                     "and no subset of a line can exceed 1.", finer[1] < cover[1] and finer[0] < cover[0] and slope <= 1))

    f, unk, t = -1, 0, 1
    printed = {(x, y): (t if x <= y else y) for x in (f, unk, t) for y in (f, unk, t)}
    lukas = {(x, y): min(t, t - x + y) for x in (f, unk, t) for y in (f, unk, t)}
    diff = [k for k in printed if printed[k] != lukas[k]]
    label = {f: "F", unk: "U", t: "T"}
    out.append(claim("Eq. 199: the printed implication differs from Łukasiewicz's at "
                     + ", ".join(f"{label[x]} → {label[y]} (printed {label[printed[x, y]]}, Łukasiewicz {label[lukas[x, y]]})" for x, y in diff)
                     + "; it is Gödel's implication.", diff == [(unk, f)]))
    lhs, rhs = -printed[unk, unk], min(unk, -unk)
    out.append(claim(f"Eq. 199: ¬(A → B) = A ∧ ¬B fails at A = B = U: left {label[lhs]}, right {label[rhs]}.", lhs != rhs))

    phi = (1 + math.sqrt(5)) / 2
    options = {"plan 1": 0.3, "plan 2": 0.7}
    shifted = {k: v + 5.0 * phi + 2.0 * 0.0 for k, v in options.items()}
    out.append(claim(f"Eq. 203: adding α_φ·φ = 5 × {phi:.6f} to every plan leaves the maximiser unchanged, as any constant does.",
                     max(options, key=options.get) == max(shifted, key=shifted.get)))
    return out


def render() -> str:
    return "\n".join(part_a() + part_b()) + "\n"


def refresh_manifest() -> None:
    manifest = DOC.parent / "MANIFEST.tsv"
    files = [DOC, DOC.with_suffix(".tex")]
    keep = [row for row in manifest.read_text(encoding="utf-8").splitlines()
            if row.split("\t")[0] not in {f.name for f in files}]
    keep += [f"{f.name}\t{hashlib.md5(f.read_bytes()).hexdigest()}\tauthored here" for f in files]
    manifest.write_text("\n".join(keep) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    if "--manifest" in argv:
        refresh_manifest()
        return 0
    text = render()
    broken = [c for c, ok in CLAIMS if not ok]
    if "--write" in argv or "--check" in argv:
        doc = DOC.read_text(encoding="utf-8")
        head, rest = doc.split(BEGIN, 1)
        old, tail = rest.split(END, 1)
        new = f"\n{text}"
        if "--write" in argv:
            DOC.write_text(head + BEGIN + new + END + tail, encoding="utf-8")
        elif old != new:
            print("FAIL: the results block in FINAL-EQUATION.md is stale: run with --write")
            return 1
        print(f"{len(CLAIMS) - len(broken)} of {len(CLAIMS)} claims hold")
    else:
        print(text, end="")
    for c in broken:
        print(f"FAIL: {c}")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
