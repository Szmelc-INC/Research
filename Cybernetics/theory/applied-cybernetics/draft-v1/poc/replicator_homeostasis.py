"""
replicator_homeostasis.py — First-order cybernetics: replicator dynamics and
homeostatic regulation.

Demonstrates two self-regulating feedback loops:

  1. Replicator dynamics for the hawk-dove game (evolutionary game theory).
     The frequency of hawks p evolves as a feedback loop on fitness:
         dp/dt = p * (f_hawk(p) - phi(p))
     Verified properties:
       - convergence to the evolutionarily stable strategy (ESS) p* = V/C
       - at the ESS, the two strategies have equal fitness (Nash/ESS
         condition); note that for frequency-DEPENDENT fitness, mean fitness
         is not guaranteed to be monotone, so we do not assert that.
  2. Homeostatic regulation of an essential variable with a PI controller and
     a feedforward (allostatic/anticipatory) term. A disturbance pushes the
     variable away from its set-point; the loop restores it. Verified
     properties:
       - the variable returns to the set-point after the disturbance passes
       - the deviation during the disturbance stays bounded

Pure standard library. Deterministic.
"""

# ---------------------------------------------------------------------------
# 1. Replicator dynamics (hawk-dove)
# ---------------------------------------------------------------------------

def hawk_dove_payoffs(V, C):
    """Payoff matrix. Row = own strategy, column = opponent strategy.
    Strategies: 0 = dove, 1 = hawk.
    dove vs dove -> V/2 ; dove vs hawk -> 0
    hawk vs dove -> V   ; hawk vs hawk -> (V - C)/2
    """
    return [[V / 2.0, 0.0],
            [V, (V - C) / 2.0]]


def replicator_step(x, A, dt=0.1):
    """One discrete step (Euler) of the replicator equation:
       dx_i/dt = x_i * ((A x)_i - x^T A x)
    x: list of frequencies; A: payoff matrix.
    """
    n = len(x)
    fitness = [sum(A[i][j] * x[j] for j in range(n)) for i in range(n)]
    mean_fitness = sum(x[i] * fitness[i] for i in range(n))
    new_x = [x[i] + x[i] * (fitness[i] - mean_fitness) * dt for i in range(n)]
    new_x = [max(0.0, v) for v in new_x]
    total = sum(new_x)
    return [v / total for v in new_x], fitness, mean_fitness


def run_replicator_experiment():
    V = 2.0
    C = 4.0
    A = hawk_dove_payoffs(V, C)
    p_star = V / C          # predicted hawk frequency at the ESS (0.5)

    x = [0.85, 0.15]       # (dove, hawk) initial frequencies
    start_fitness = None
    end_fitness = None
    start_phi = None
    end_phi = None
    for t in range(2000):
        x, fitness, phi = replicator_step(x, A)
        if t == 0:
            start_fitness = fitness[:]
            start_phi = phi
    end_fitness = fitness
    end_phi = phi

    final_hawk = x[1]
    # ESS/Nash condition: at equilibrium, both strategies have equal fitness
    payoff_gap = abs(end_fitness[0] - end_fitness[1])

    print("=== Replicator dynamics (hawk-dove, V=2, C=4) ===")
    print(f"initial frequencies (dove, hawk) = (0.85, 0.15)")
    print(f"final hawk frequency = {final_hawk:.6f}")
    print(f"predicted ESS p* = V/C = {p_star:.4f}")
    print(f"|final - p*| = {abs(final_hawk - p_star):.2e}")
    print(f"mean fitness: start = {start_phi:.4f}, end = {end_phi:.4f}")
    print(f"payoff gap at equilibrium |f_dove - f_hawk| = {payoff_gap:.2e}")
    print()

    checks = {
        "converged to ESS (|p - p*| < 1e-3)": abs(final_hawk - p_star) < 1e-3,
        "ESS Nash condition (payoff gap < 1e-6)": payoff_gap < 1e-6,
    }
    return checks


# ---------------------------------------------------------------------------
# 2. Homeostatic regulation (PI + feedforward)
# ---------------------------------------------------------------------------

class Homeostat:
    """Regulates an essential variable y to set-point r under disturbance d(t).

    Continuous model:
        dy/dt = -y + u + d(t)                 (leaky integrator plant)
        u     = Kp*e + Ki*integral(e) + u_ff  (PI + feedforward)
    The feedforward term u_ff anticipates a known/predicted disturbance
    (allostasis), while the integral term removes the remaining steady-state
    error (classic homeostasis).
    """

    def __init__(self, setpoint=5.0, Kp=2.0, Ki=2.0, dt=0.05,
                 u_min=-10.0, u_max=10.0):
        self.r = setpoint
        self.Kp = Kp
        self.Ki = Ki
        self.dt = dt
        self.u_min = u_min
        self.u_max = u_max
        self.y = setpoint
        self.integral = 0.0

    def step(self, d, u_ff=0.0):
        e = self.r - self.y
        self.integral += e * self.dt
        u = self.Kp * e + self.Ki * self.integral + u_ff
        u = min(self.u_max, max(self.u_min, u))
        self.y += (-self.y + u + d) * self.dt
        return self.y


def run_homeostasis_experiment():
    h = Homeostat(setpoint=5.0, Kp=2.0, Ki=2.0, dt=0.05)

    # phase 1: no disturbance, settle at set-point
    for _ in range(100):
        h.step(0.0, u_ff=0.0)

    # phase 2: step disturbance d = +1.0, anticipated by feedforward u_ff=1
    during = []
    for _ in range(100):
        y = h.step(1.0, u_ff=1.0)
        during.append(abs(5.0 - y))

    # phase 3: remove disturbance and feedforward, let the loop recover
    for _ in range(500):
        h.step(0.0, u_ff=0.0)

    # final steady-state error over the last 50 steps of a continuation
    errs = []
    for _ in range(50):
        y = h.step(0.0, u_ff=0.0)
        errs.append(abs(5.0 - y))
    final_err = max(errs)
    max_dev_during = max(during)

    print("=== Homeostatic regulation (PI + feedforward) ===")
    print(f"set-point r = 5.0")
    print(f"max deviation during disturbance = {max_dev_during:.4f}")
    print(f"steady-state error after recovery = {final_err:.2e}")
    print()

    checks = {
        "deviation bounded during disturbance (< 0.5)": max_dev_during < 0.5,
        "recovered to set-point (error < 1e-2)": final_err < 1e-2,
    }
    return checks


def main():
    all_checks = {}
    all_checks.update(run_replicator_experiment())
    all_checks.update(run_homeostasis_experiment())

    print("=== VERIFICATION SUMMARY ===")
    all_pass = True
    for name, passed in all_checks.items():
        print(f"  [{'PASS' if passed else 'FAIL'}] {name}")
        all_pass = all_pass and passed
    print(f"\nOVERALL: {'ALL CHECKS PASSED' if all_pass else 'SOME CHECKS FAILED'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
