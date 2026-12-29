#!/usr/bin/env python3
"""Compare env.py with the class printed in whitepaper rev2 §4 on random action sequences (runs that class)."""
import re
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True  # `make check` rejects files missing from the manifest

from env import ProjectMDP

MD = Path(__file__).resolve().parent.parent / "whitepaper/autonomous-capability-acceleration-whitepaper-rev2.md"


def main(episodes: int = 1000) -> None:
    src = re.search(r"^class ProjectMDP:.*?(?=^class )", MD.read_text(), re.S | re.M).group(0)
    ns = {"np": np}
    exec(src, ns)
    rng = np.random.default_rng(0)
    err = {"phi": 0.0, "reward": 0.0, "observation": 0.0}
    for ep in range(episodes):
        lam = 0.5 * (ep % 2)
        a, b = ns["ProjectMDP"](30, lam), ProjectMDP(30, lam)
        for act in rng.integers(0, 5, 30):
            (oa, ra, _, ia), (ob, rb, _, ib) = a.step(int(act)), b.step(int(act))
            for k, d in (("phi", abs(ia["phi"] - ib["phi"])),
                         ("reward", abs(ra - rb)), ("observation", np.abs(oa - ob).max())):
                err[k] = max(err[k], float(d))
    for k, v in err.items():
        print(f"max |published - env.py| {k}: {v:.2e}")
    assert max(err.values()) == 0.0, "env.py differs from the published class"


if __name__ == "__main__":
    main()
