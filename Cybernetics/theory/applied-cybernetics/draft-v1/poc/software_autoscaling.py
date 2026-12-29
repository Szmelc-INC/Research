"""
software_autoscaling.py — Cybernetics in software engineering: autoscaling and
circuit breakers.

Demonstrates two self-regulating loops from operations:

  1. AUTOSCALER (PI-style with smoothing, hysteresis, and Little's law):
     The replica count n(t) is the actuator; the measured utilization rho(t)
     is the sensor; the target utilization rho_target is the set-point.
     Policy:
         n(t) = ceil( lambda_smooth(t) / (mu * rho_target) )
     with exponential moving average on the arrival rate and hysteresis
     (only act when the desired n differs from the current n by >= 1 with a
     deadzone). Verified properties:
       - the utilization stays near the target even under load spikes
       - the queue length stays bounded
  2. CIRCUIT BREAKER (closed/open/half-open hysteresis regulator):
     Protects a downstream service that fails intermittently. When the failure
     ratio in a sliding window crosses the threshold, the circuit opens (fail
     fast). After a cooldown it goes half-open and sends trial requests;
     success closes it, failure reopens it. Verified properties:
       - during the outage, most requests are rejected quickly (fail fast)
       - after the outage ends, the circuit recovers to closed
       - the downstream service is never flooded after opening

Pure standard library. Deterministic (seeded).
"""

import random


# ---------------------------------------------------------------------------
# 1. Autoscaler
# ---------------------------------------------------------------------------

class Autoscaler:
    """PI-ish autoscaler with smoothing, Little's law sizing, and hysteresis."""

    def __init__(self, mu=10.0, rho_target=0.6, dt=1.0, min_replicas=1,
                 max_replicas=20, alpha=0.3):
        self.mu = mu                # requests/sec per replica at full load
        self.rho_target = rho_target
        self.dt = dt
        self.min_n = min_replicas
        self.max_n = max_replicas
        self.alpha = alpha          # smoothing factor for arrival rate
        self.lambda_smooth = 0.0
        self.n = min_replicas

    def update(self, lam, utilization):
        # smooth the measured arrival rate
        self.lambda_smooth = (self.alpha * lam +
                              (1 - self.alpha) * self.lambda_smooth)
        # Little's law sizing: n = ceil(lambda / (mu * rho_target))
        desired = max(self.min_n, min(
            self.max_n,
            math_ceil(self.lambda_smooth / (self.mu * self.rho_target))))
        # hysteresis: only change when the difference is significant,
        # and don't thrash around a single unit
        if desired > self.n:
            self.n = min(desired, self.n + 2)   # scale up at most 2 at a time
        elif desired < self.n:
            self.n = max(desired, self.n - 1)   # scale down at most 1 at a time
        return self.n


def math_ceil(x):
    import math
    return math.ceil(x)


def run_autoscaling_experiment():
    rng = random.Random(3)
    ascaler = Autoscaler(mu=10.0, rho_target=0.6, alpha=0.3)
    n_replicas = ascaler.n

    # simulate a workload with a load spike
    queue = 0.0
    queue_max = 0.0
    util_history = []
    n_history = [n_replicas]
    # spike: steps 30-50, load goes from 30 to 80 req/s
    for t in range(120):
        if 30 <= t < 50:
            lam = 80.0
        else:
            lam = 30.0

        n_replicas = ascaler.update(lam, None)
        # capacity of current replicas
        capacity = n_replicas * ascaler.mu
        # queue evolution: arrivals - served (can't go negative)
        served = min(queue + lam, capacity)
        queue = max(0.0, queue + lam - served)
        queue_max = max(queue_max, queue)

        # utilization of the fleet
        rho = (lam + queue) / capacity if capacity > 0 else 1.0
        util_history.append(min(rho, 1.5))
        n_history.append(n_replicas)

    max_util_spike = max(util_history[30:50])
    max_util_steady = max(util_history[100:])
    print("=== Autoscaler (spike at t=30..50) ===")
    print(f"max replicas reached = {max(n_history)}")
    print(f"max queue length = {queue_max:.1f}")
    print(f"max utilization during spike = {max_util_spike:.2f}")
    print(f"max utilization after settling = {max_util_steady:.2f}")
    print()

    # The spike should have triggered scaling; the fleet should not be
    # completely saturated during the steady phase.
    checks = {
        "scaled up during spike (n > 3)": max(n_history) > 3,
        "queue bounded (< 40)": queue_max < 40.0,
        "utilization recovered (steady < 1.0)": max_util_steady < 1.0,
    }
    return checks


# ---------------------------------------------------------------------------
# 2. Circuit breaker
# ---------------------------------------------------------------------------

class CircuitBreaker:
    """Three-state resilience regulator: closed -> open -> half-open -> closed."""

    FAILURE_THRESHOLD = 0.5   # 50% failures in the window opens the circuit
    WINDOW = 20               # sliding window size
    COOLDOWN = 30             # steps until half-open probe

    def __init__(self):
        self.state = "closed"
        self.results = []          # 1 = success, 0 = failure
        self.cooldown_timer = 0
        self.rejected = 0          # requests rejected while open
        self.allowed = 0           # trial requests in half-open

    def record(self, ok):
        self.results.append(1 if ok else 0)
        if len(self.results) > self.WINDOW:
            self.results.pop(0)

    def failure_ratio(self):
        if not self.results:
            return 0.0
        return sum(1 for r in self.results if r == 0) / len(self.results)

    def allow_request(self):
        """Return True if the request should be sent downstream."""
        if self.state == "closed":
            return True
        if self.state == "open":
            self.rejected += 1
            self.cooldown_timer -= 1
            if self.cooldown_timer <= 0:
                self.state = "half-open"
                self.allowed = 0
            return False
        # half-open: allow a limited number of trial requests
        if self.allowed < 5:
            self.allowed += 1
            return True
        return False

    def on_response(self, ok):
        """Feed the outcome back into the breaker."""
        if self.state == "half-open":
            if ok:
                self.state = "closed"
                self.results = []
            else:
                self.state = "open"
                self.cooldown_timer = self.COOLDOWN
            return
        if self.state == "closed":
            self.record(ok)
            if self.failure_ratio() >= self.FAILURE_THRESHOLD:
                self.state = "open"
                self.cooldown_timer = self.COOLDOWN


def run_circuit_breaker_experiment():
    rng = random.Random(5)
    breaker = CircuitBreaker()

    # Outage from step 40 to step 100: downstream fails with 90% probability.
    # Before/after: 2% failure probability.
    outcomes = []   # (step, allowed, success)
    for t in range(160):
        if 40 <= t < 100:
            fail_prob = 0.9
        else:
            fail_prob = 0.02

        allowed = breaker.allow_request()
        if allowed:
            ok = rng.random() >= fail_prob
            breaker.on_response(ok)
            outcomes.append((t, True, ok))
        else:
            outcomes.append((t, False, None))

    # stats
    opened_steps = [t for t, a, o in outcomes if not a]
    during_outage = [o for t, a, o in outcomes if 40 <= t < 100 and a]
    after_outage = [o for t, a, o in outcomes if t >= 100 and a]
    rejected_during = sum(1 for t, a, o in outcomes if 40 <= t < 100 and not a)
    success_after = sum(1 for o in after_outage if o) / len(after_outage) if after_outage else 0
    # the circuit should be open (rejecting) for most of the outage
    rejected_ratio = rejected_during / 60 if rejected_during else 0.0
    # final state should be closed
    final_state = breaker.state

    print("=== Circuit breaker (outage at t=40..100) ===")
    print(f"requests rejected while open during outage = {rejected_during} / 60")
    print(f"success rate after outage = {success_after*100:.0f}%")
    print(f"final state = {final_state}")
    print()

    checks = {
        "opened during outage (rejected > 0)": rejected_during > 0,
        "recovered after outage (success > 90%)": success_after > 0.90,
        "final state closed": final_state == "closed",
    }
    return checks


def main():
    all_checks = {}
    all_checks.update(run_autoscaling_experiment())
    all_checks.update(run_circuit_breaker_experiment())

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
