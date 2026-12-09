"""V96 observed-only early reactivation with duty-debt, risk and geometric shields.

Only sensor-source sensing may sleep; relay forwarding remains available.
The simulator *privately* evaluates withheld offers as unmet packet demand.
No action sees the contemporaneous demand of a sleeping source or future faults.
This is a synthetic proof-of-concept, not a hardware QoS guarantee.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import sqrt
from v95_service_guard import ServiceGuardConfig, ServiceConstrainedActivationACO
from v94_activation import activation_footprint, candidate_duty_plan
from v93_coverage import sensing_masks, rooted_alive_nodes

@dataclass(frozen=True)
class SafeReactivationConfig(ServiceGuardConfig):
    warmup_rounds: int = 6
    feedback_window: int = 4
    min_recent_service: float = 0.8
    min_average_service: float = 0.85
    max_predicted_suppression: float = 0.045
    max_sleep_consecutive: int = 2
    max_sleep_fraction: float = 0.09
    max_sensors_to_sleep: int = 4
    min_offered_rate_fraction: float = 0.96
    min_connected_coverage_fraction: float = 0.992
    min_sensing_coverage_fraction: float = 0.992
    early_wake_service_floor: float = 0.81
    min_trailing_service_for_sleep: float = 0.85
    min_last_two_service_for_sleep: float = 0.83
    rapid_service_drop: float = 0.07
    fault_wake_cooldown_rounds: int = 2
    min_awake_after_wake: int = 2
    max_per_source_sleep_debt: float = 0.52
    max_total_sleep_debt: float = 1.75
    demand_uncertainty_weight: float = 0.22

class ServiceSafeReactivationACO(ServiceConstrainedActivationACO):
    """V95 successor with strictly earlier waking and conservative demand debt."""

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or SafeReactivationConfig(), *risks)
        self.awake_streak = {}
        self.sleep_debt = {}
        self.awake_observations = {}
        self.last_fault_round = -100000
        self.last_observed_failed = frozenset()
        self._duty_round = 0
        self.early_wake_rounds = 0
        self.guard_rejects = 0
        self.uncertainty_wakes = 0
        self.duty_reason_counts = {}

    def choose_guarded(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        self._duty_round = round_idx
        f = frozenset(observed_faults)
        if f != self.last_observed_failed:
            self.last_fault_round = round_idx
            self.last_observed_failed = f
        return super().choose_guarded(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)

    def schedule_guarded(self, net, battery, tree, history):
        if self._cached_masks is None:
            self._cached_masks = sensing_masks(net)
        proposal = candidate_duty_plan(net, battery, tree, history, self.config, self.slept_counts, masks=self._cached_masks)
        result = self.guard_duty(net, battery, tree, history, proposal['awake'], already_counted=False)
        self._duty_round += 1
        return result

    def guard_duty(self, net, battery, tree, history, proposed_awake, already_counted=False):
        self._init_estimates(history, len(battery))
        alive = frozenset((i for i in range(1, len(battery)) if battery[i] > 1e-12))
        proposed = set(proposed_awake) & alive
        rates = self.estimated_rates
        recent = self.observed_service[-self.config.feedback_window:]
        last2 = recent[-2:]
        feedback_stable = len(self.observed_service) >= self.config.warmup_rounds and len(recent) >= self.config.feedback_window and (min(recent) >= self.config.min_recent_service) and (sum(recent) / len(recent) >= self.config.min_average_service) and (min(last2) >= self.config.min_last_two_service_for_sleep)
        trending_down = len(recent) >= 2 and max(recent[:-1]) - recent[-1] >= self.config.rapid_service_drop
        recent_fault = self._duty_round - self.last_fault_round <= self.config.fault_wake_cooldown_rounds
        urgent = bool(recent) and recent[-1] < self.config.early_wake_service_floor or trending_down or recent_fault
        may_sleep = bool(feedback_stable and (not urgent))
        awake = proposed.copy() if may_sleep else set(alive)
        masks, denom = self._cached_masks if self._cached_masks is not None else sensing_masks(net)
        self._cached_masks = (masks, denom)
        rooted = rooted_alive_nodes(net, tree, battery)
        base_cov, base_conn = activation_footprint(masks, denom, alive, rooted)
        upper = {}
        for i in alive:
            rate = min(1.0, max(0.0, rates[i]))
            count = self.awake_observations.get(i, len(history))
            upper[i] = min(1.0, rate + self.config.demand_uncertainty_weight * sqrt(max(1e-05, rate * (1 - rate)) / max(1, count)))
        total_pred = sum((rates[i] for i in alive))
        total_upper = sum((upper[i] for i in alive))

        def predicted_lost():
            return sum((rates[i] for i in alive - awake)) / max(1e-12, total_pred)

        def upper_lost():
            return sum((upper[i] for i in alive - awake)) / max(1e-12, total_upper)

        def geometry_ok():
            s, c = activation_footprint(masks, denom, awake, rooted)
            return s + 1e-09 >= base_cov * self.config.min_sensing_coverage_fraction and c + 1e-09 >= base_conn * self.config.min_connected_coverage_fraction
        for i in sorted(alive - awake, key=lambda x: (-upper[x], x)):
            must_wake = self.sleep_streak.get(i, 0) >= self.config.max_sleep_consecutive or self.awake_streak.get(i, 100) < self.config.min_awake_after_wake or self.sleep_debt.get(i, 0.0) + upper[i] > self.config.max_per_source_sleep_debt or (sum(self.sleep_debt.values()) + sum((upper[j] for j in alive - awake)) > self.config.max_total_sleep_debt) or (upper_lost() > self.config.max_predicted_suppression + 1e-12) or (predicted_lost() > self.config.max_predicted_suppression + 1e-12) or (not geometry_ok())
            if must_wake:
                awake.add(i)
        if not geometry_ok() or upper_lost() > self.config.max_predicted_suppression + 1e-09:
            awake = set(alive)
        if not may_sleep:
            self.guard_rejects += int(bool(alive - proposed))
        woken = awake - proposed
        if already_counted:
            for i in woken:
                n = self.slept_counts.get(i, 0)
                if n <= 1:
                    self.slept_counts.pop(i, None)
                else:
                    self.slept_counts[i] = n - 1
        else:
            for i in alive - awake:
                self.slept_counts[i] = self.slept_counts.get(i, 0) + 1
        for i in alive:
            if i in awake:
                if self.sleep_streak.get(i, 0) > 0:
                    self.awake_streak[i] = 0
                else:
                    self.awake_streak[i] = self.awake_streak.get(i, 0) + 1
                self.sleep_streak[i] = 0
                self.sleep_debt[i] = max(0.0, self.sleep_debt.get(i, 0.0) * 0.4)
            else:
                self.sleep_streak[i] = self.sleep_streak.get(i, 0) + 1
                self.awake_streak[i] = 0
                self.sleep_debt[i] = self.sleep_debt.get(i, 0.0) + upper[i]
        if woken:
            self.wake_interventions += 1
            if urgent:
                self.early_wake_rounds += 1
        if woken and may_sleep:
            self.uncertainty_wakes += 1
        reason = 'urgent_feedback_or_fault' if urgent else 'feedback_not_stable' if not feedback_stable else 'bounded_sleep'
        self.duty_reason_counts[reason] = self.duty_reason_counts.get(reason, 0) + 1
        diag = {'v95_feedback_ready': bool(may_sleep), 'v95_recent_service_estimate': round(sum(recent) / len(recent), 7) if recent else None, 'v95_predicted_suppression_fraction': round(predicted_lost(), 7), 'v95_woken_count': len(woken), 'v95_slept_count': len(alive - awake), 'v95_wake_interventions_total': self.wake_interventions, 'v96_guard_reason': reason, 'v96_early_wake': bool(woken and urgent), 'v96_upper_suppression_fraction': round(upper_lost(), 7), 'v96_max_sleep_streak': max([self.sleep_streak.get(i, 0) for i in alive], default=0), 'v96_sleep_debt': round(sum(self.sleep_debt.values()), 7), 'v96_wake_interventions_total': self.wake_interventions}
        self.last_guard = diag
        return (frozenset(awake), diag)

    def observe(self, awake, observed_row, delivered):
        for i in awake:
            self.awake_observations[i] = self.awake_observations.get(i, 0) + 1
        return super().observe(awake, observed_row, delivered)
