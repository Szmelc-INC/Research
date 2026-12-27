#!/usr/bin/env python3
"""How often does the homeostat of PoC 1 C recover? The same experiment over many seeds.

One seed shows that ultrastability can work; this script measures how reliably it does.

Usage: homeostat_robustness.py [--out DIR] [--seeds N]
Exit code 0 only if every claimed behaviour is observed.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "algorithms"))
from cybernetics.homeostat import homeostat  # noqa: E402

HERE = Path(__file__).resolve().parent.parent  # applied-cybernetics/


def epochs(args: tuple[bool, int]) -> list[dict]:
    return homeostat(*args)[4]


def share(flags: list[bool]) -> float:
    return round(sum(flags) / len(flags), 3)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=HERE)
    ap.add_argument("--seeds", type=int, default=200)
    args = ap.parse_args()
    res: dict = {"seeds": args.seeds, "variants": {}}
    with Pool(max(1, min(8, (os.cpu_count() or 2) // 2))) as pool:
        for name, ultra in (("ultrastable", True), ("single_loop", False)):
            runs = pool.map(epochs, [(ultra, s) for s in range(args.seeds)])
            res["variants"][name] = {
                "stable_after_change": [share([r[i]["max_re_eig_at_end"] < 0 for r in runs]) for i in (1, 2)],
                "in_bounds_after_change": [share([r[i]["essential_vars_in_bounds_last20s"] for r in runs])
                                           for i in (1, 2)],
                "stable_after_both": share([all(e["max_re_eig_at_end"] < 0 for e in r[1:]) for r in runs]),
                "in_bounds_but_unstable": share([any(e["essential_vars_in_bounds_last20s"]
                                                     and e["max_re_eig_at_end"] >= 0 for e in r[1:]) for r in runs]),
            }
    u, s = res["variants"]["ultrastable"], res["variants"]["single_loop"]
    res["checks"] = {
        "the second loop recovers from most single changes": min(u["stable_after_change"]) > 0.6,
        "but not from all of them": max(u["stable_after_change"]) < 0.95,
        "the single loop never becomes stable again": max(s["stable_after_change"]) == 0,
    }
    (args.out / "results").mkdir(parents=True, exist_ok=True)
    (args.out / "results" / "homeostat_robustness.json").write_text(json.dumps(res, indent=2) + "\n")
    for name, passed in res["checks"].items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(json.dumps(res["variants"], indent=1))
    return 0 if all(res["checks"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
