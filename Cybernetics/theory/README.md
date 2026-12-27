# Theory

- [Applied Cybernetics](applied-cybernetics/applied-cybernetics.md) (draft v0): the shared mathematics of feedback, its hard
  limits, loops that regulate loops, and what that means for software and machine learning. With
  [runnable proofs of concept](applied-cybernetics/README.md).

## Reading path

1. **What a loop is:** paper §2, then [`pid.py`](../algorithms/cybernetics/pid.py).
2. **What no loop can do:** paper §3; in numbers: [Bode's integral, dead time, requisite variety](../equations/README.md).
3. **Loops around loops:** paper §4, then [`homeostat.py`](../algorithms/cybernetics/homeostat.py) and
   [`learning_rate.py`](../algorithms/cybernetics/learning_rate.py).
4. **Loops in the wild:** [`loops/`](../loops/README.md), real ones with their failure modes.

## Kept elsewhere

- [Final Equation](https://github.com/sernik77/Research/tree/main/Mathematics/Final-Equation): the full equation catalogue. The part
  on regulation is computed in [`equations/`](../equations/README.md).
- [`feedback-loops` skill](https://github.com/sernik77/Research/tree/main/Skills/feedback-loops): the working method for agents,
  with an autoscaler example.
