"""Run the forecasting ladder on real series and in a closed loop; print the tables and save the aggregate scores.

    PYTHONPATH=algorithms python3 -m cybernetics.forecast_usage --logs DIR [--held-out] [--out FILE]

DIR holds the claude-budget samples (snapshots.jsonl, oauth-samples.jsonl). They are private: only averages leave this
script. Without --logs it runs the public parts (Nile, closed loop).
"""
from __future__ import annotations

import argparse
import json
import os
from collections.abc import Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import budget
from . import forecast as fc

STEP = 300                       # seconds per bin
WINDOW = 5 * 3600
HORIZONS = (1, 3, 6, 12, 24)     # 5, 15, 30, 60, 120 minutes


def read_windows(lines: Iterable[str], min_bins: int = 12) -> list[fc.Window]:
    """Bin the 5h-usage samples into one running total (0..1) per window.

    Several sessions report with different lag, so a window keeps its running maximum; when a reset moves (free reset),
    samples that still carry the older reset are stale and dropped.
    """
    rows = [json.loads(s) for s in lines if s.strip()]
    rows = sorted((r["ts"], round(r["h5_reset"] / 600) * 600, r["h5"] / 100) for r in rows
                  if r.get("h5") is not None and r.get("h5_reset"))
    newest, groups = 0, {}
    for ts, reset, used in rows:
        newest = max(newest, reset)
        if reset == newest and ts < reset:
            groups.setdefault(reset, []).append((ts, used))
    out, end = [], None
    for samples in groups.values():
        first = samples[0][0] // STEP
        level = np.full(int(samples[-1][0] // STEP - first) + 1, np.nan)
        high = 0.0
        for ts, used in samples:
            high = max(high, used)
            level[int(ts // STEP - first)] = high
        if len(level) >= min_bins:
            out.append(fc.Window(level, 0 if end is None else int(first - end)))
            end = first + len(level) - 1
    return out


def summary(rows: Sequence[fc.Row], horizons: Sequence[int], base: Sequence[fc.Row] | None = None) -> dict:
    """Scores per horizon; the skill against ``base`` has a 90 % bootstrap interval over windows, not over rows."""
    out = {}
    for h in horizons:
        r = [x for x in rows if x.h == h]
        if not r:
            continue
        out[h] = {"n": len(r), "crps": float(np.mean([x.crps for x in r])), "mae": float(np.mean([x.error for x in r])),
                  "cover80": float(np.mean([x.in80 for x in r])), "cover90": float(np.mean([x.in90 for x in r]))}
    ids = sorted({x.window for x in rows})
    # Each horizon weighs the same: divide by its mean score under the base forecast.
    ref = base or rows
    norm = {h: np.mean([x.crps for x in ref if x.h == h]) for h in out}
    per = {i: [x.crps / norm[x.h] for x in rows if x.window == i] for i in ids}
    total = np.array([sum(per[i]) for i in ids])
    count = np.array([len(per[i]) for i in ids])
    pick = np.random.default_rng(0).integers(len(ids), size=(2000, len(ids)))
    if base:
        b = {i: sum(x.crps / norm[x.h] for x in base if x.window == i) for i in ids}
        diff = (total - np.array([b[i] for i in ids]))
        boot = diff[pick].sum(1) / count[pick].sum(1)
        out["relative"] = float(total.sum() / count.sum())
        out["diff90"] = [float(np.quantile(boot, 0.05)), float(np.quantile(boot, 0.95))]
    return out


def score(job: tuple) -> list[fc.Row]:
    name, windows, horizons, start, stop, refit, cap = job
    return fc.evaluate(fc.LADDER[name], windows, horizons, start, stop, refit, cap)


def ladder(windows: Sequence[fc.Window], horizons: Sequence[int], start: int, stop: int | None, cap: float,
           refit: int) -> dict[str, list[fc.Row]]:
    """Every rung on identical origins, a few at a time."""
    jobs = [(name, windows, horizons, start, stop, refit, cap) for name in fc.LADDER]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        return dict(zip(fc.LADDER, pool.map(score, jobs)))


def closed_loop(seeds: int = 20, first: int = 100) -> dict:
    """Constant cap against learning caps when the true burn is not the planner's constant.

    The weekly allowance is made ample, so that only the 5h cap decides. ``over`` = share of 5h windows that pass the
    pause line, ``used`` = mean use at the end of a window: a cap that never runs anybody would score 0 on both.
    """
    c = budget.Consts(ratio=1e-4)

    def scenario(kind: str, rng: np.random.Generator):
        burst = rng.gamma(2.0, 0.5, 700)           # mean 1, per check
        factor = {"as estimated": lambda t: 1.0, "3x the estimate": lambda t: 3.0,
                  "drifts 0.5x to 3x": lambda t: 0.5 + 2.5 * t / 168, "bursts, mean 1x": lambda t: burst[round(t * 4)],
                  "bursts, mean 2x": lambda t: 2 * burst[round(t * 4)]}[kind]
        return lambda t: c.b5 * factor(t)

    caps = {"constant": lambda: None, "learned mean": lambda: budget.BurnForecast(c, None),
            "learned 95 % quantile": lambda: budget.BurnForecast(c, 0.95),
            "quantile + calibration loop": lambda: budget.BurnForecast(c, 0.95, gain=0.5)}
    out = {}
    for kind in ("as estimated", "3x the estimate", "drifts 0.5x to 3x", "bursts, mean 1x", "bursts, mean 2x"):
        out[kind] = {}
        for name, cap in caps.items():
            peaks = []
            for seed in range(first, first + (seeds if "bursts" in kind else 1)):
                rows = budget.simulate(scenario(kind, np.random.default_rng(seed)), 165, c=c, cap=cap())
                peaks.append(np.diff([r[2] for r in rows][::20]) / c.ratio)      # u7 also counts the last check
            p = np.concatenate(peaks)
            out[kind][name] = {"over": float(np.mean(p > c.pause5 + 1e-9)), "used": float(p.mean()),
                               "idle": float(np.mean(p < 1e-9)),
                               "peak": float(p.max())}
    return out


def show(title: str, table: dict, horizons: Sequence[int]) -> None:
    print(f"\n{title}\n{'rung':34s} rel   [90 % of diff]   " + "  ".join(f"h={h}: crps c80 c90" for h in horizons))
    for name, s in table.items():
        cells = "  ".join(f"{s[h]['crps']:.4g} {s[h]['cover80']:.2f} {s[h]['cover90']:.2f}" for h in horizons if h in s)
        print(f"{name:34s} {s['relative']:.3f} [{s['diff90'][0]:+.3f} {s['diff90'][1]:+.3f}]  {cells}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--logs", type=Path)
    ap.add_argument("--held-out", action="store_true", help="score the last windows (look once)")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    result = {}
    nile = ladder(fc.nile_windows(), (1, 2, 5), 5, None, float("inf"), 1)
    result["nile"] = {k: summary(v, (1, 2, 5), nile["climatology"]) for k, v in nile.items()}
    show("Nile, 1921-1970", result["nile"], (1, 2, 5))
    if args.logs:
        lines = [s for f in ("snapshots.jsonl", "oauth-samples.jsonl") for s in (args.logs / f).open()]
        windows = read_windows(lines)
        split = len(windows) - 8
        a, b = (split, None) if args.held_out else (10, split)
        rows = ladder(windows, HORIZONS, a, b, 1.0, 4)
        part = "held out" if args.held_out else "development"
        for label, keep in (("all", lambda r: True), ("active, below 0.89", lambda r: r.active and r.level < 0.89)):
            sub = {k: [r for r in v if keep(r)] for k, v in rows.items()}
            table = {k: summary(v, HORIZONS, sub["climatology"]) for k, v in sub.items()}
            result[f"usage, {part}, {label}"] = table
            show(f"5h usage, {part}, {label} ({len({r.window for r in sub['climatology']})} windows)", table, HORIZONS)
    result["closed loop"] = closed_loop()
    print("\nclosed loop: share of windows over the pause line / mean use / worst peak")
    for kind, row in result["closed loop"].items():
        cells = (f"{k}: {v['over']:.2f} / {v['used']:.2f} / {v['peak']:.2f}" for k, v in row.items())
        print(f"{kind:20s}" + "  ".join(cells))
    if args.out:                       # a held-out run adds its tables to those of the development run
        old = json.loads(args.out.read_text()) if args.out.exists() else {}
        text = json.dumps(old | result, indent=1, default=float)
        short = json.loads(text, parse_float=lambda s: float(f"{float(s):.4g}"))
        args.out.write_text(json.dumps(short, indent=1) + "\n")


if __name__ == "__main__":
    main()
