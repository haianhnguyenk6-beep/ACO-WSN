"""V95 past-only feedback controller over V94 joint coverage / relay-only duty plan.

Sleeping disables a sensor's sensing/source traffic, NOT its forwarding radio.
Observed-service estimates use only offers from *awake* sensors and an EWMA
learned from earlier awake samples for sleeping sensors. The hidden evaluator
never passes the sleeping sensor's contemporaneous offered packet to policy.

No physical battery model, QoS guarantee, or conditional statistical coverage
is claimed. V94 and V69 use identical physical sensing-cost accounting.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import deque
from v94_activation import ActivationConfig, JointCoverageActivationACO, candidate_duty_plan, activation_footprint
from v93_coverage import sensing_masks, rooted_alive_nodes
from v69_data import observed_rates

@dataclass(frozen=True)
class ServiceGuardConfig(ActivationConfig):
    warmup_rounds: int = 5
    feedback_window: int = 5
    min_recent_service: float = 0.76
    min_average_service: float = 0.82
    max_predicted_suppression: float = 0.055
    max_sleep_consecutive: int = 3
    max_sleep_fraction: float = 0.12
    min_offered_rate_fraction: float = 0.94
    min_connected_coverage_fraction: float = 0.985
    min_sensing_coverage_fraction: float = 0.985
    ewma_alpha: float = 0.24

class ServiceConstrainedActivationACO(JointCoverageActivationACO):
    """Wrapper: proposed V94 duty plan is narrowed by past-only service feedback.

    Route admission still uses all the V69..V94 inherited shields. A rejected
    route restores inherited pheromone as before. This layer never alters the
    physical tree to hide lost packets or coverage.
    """

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or ServiceGuardConfig(), *risks)
        self.estimated_rates = None
        self.observed_service = []
        self.last_awake = None
        self.sleep_streak = {}
        self.wake_interventions = 0
        self.last_guard = {}
        self._cached_masks = None

    def _init_estimates(self, history, n):
        if self.estimated_rates is None:
            self.estimated_rates = list(observed_rates(history, n))

    def guard_duty(self, net, battery, tree, history, proposed_awake, already_counted=False):
        """Guard one proposal; call once per round, before hidden offers revealed."""
        self._init_estimates(history, len(battery))
        alive = frozenset((i for i in range(1, len(battery)) if battery[i] > 1e-12))
        prelim = set(alive) - set(proposed_awake)
        rate = self.estimated_rates
        total = sum((rate[i] for i in alive))
        recent = self.observed_service[-self.config.feedback_window:]
        allowed = len(self.observed_service) >= self.config.warmup_rounds and recent and (min(recent) >= self.config.min_recent_service) and (sum(recent) / len(recent) >= self.config.min_average_service)
        awake = set(proposed_awake) & set(alive) if allowed else set(alive)

        def predicted_lost():
            return sum((rate[i] for i in alive if i not in awake)) / max(1e-12, total)
        for i in sorted(alive - awake, key=lambda x: (-rate[x], x)):
            if self.sleep_streak.get(i, 0) >= self.config.max_sleep_consecutive or predicted_lost() > self.config.max_predicted_suppression + 1e-12:
                awake.add(i)
        if self._cached_masks is None:
            self._cached_masks = sensing_masks(net)
        masks, denom = self._cached_masks
        rooted = rooted_alive_nodes(net, tree, battery)
        base_s, base_c = activation_footprint(masks, denom, alive, rooted)

        def valid():
            s, c = activation_footprint(masks, denom, awake, rooted)
            return s + 1e-08 >= base_s * self.config.min_sensing_coverage_fraction and c + 1e-08 >= base_c * self.config.min_connected_coverage_fraction
        for i in sorted(alive - awake, key=lambda x: (-rate[x], x)):
            if not valid():
                awake.add(i)
        assert valid() and predicted_lost() <= self.config.max_predicted_suppression + 1e-09
        if already_counted:
            for i in prelim & awake:
                n = self.slept_counts.get(i, 0)
                if n <= 1:
                    self.slept_counts.pop(i, None)
                else:
                    self.slept_counts[i] = n - 1
        else:
            for i in alive - awake:
                self.slept_counts[i] = self.slept_counts.get(i, 0) + 1
        for i in alive:
            self.sleep_streak[i] = self.sleep_streak.get(i, 0) + 1 if i not in awake else 0
        if prelim and len(awake) > len(proposed_awake):
            self.wake_interventions += 1
        diag = {'v95_feedback_ready': bool(allowed), 'v95_recent_service_estimate': round(sum(recent) / len(recent), 7) if recent else None, 'v95_predicted_suppression_fraction': round(predicted_lost(), 7), 'v95_woken_count': len(awake - set(proposed_awake)), 'v95_slept_count': len(alive - awake), 'v95_wake_interventions_total': self.wake_interventions}
        self.last_guard = diag
        return (frozenset(awake), diag)

    def choose_guarded(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        tree, info, awake = super().choose_joint(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        actual, diag = self.guard_duty(net, battery, tree, history, awake, already_counted=True)
        return (tree, {**info, **diag}, actual)

    def schedule_guarded(self, net, battery, tree, history):
        if self._cached_masks is None:
            self._cached_masks = sensing_masks(net)
        proposed = candidate_duty_plan(net, battery, tree, history, self.config, self.slept_counts, masks=self._cached_masks)
        return self.guard_duty(net, battery, tree, history, proposed['awake'], already_counted=False)

    def observe(self, awake, observed_row, delivered):
        """Only past awake-source offers, never private sleeping-source demand."""
        if self.estimated_rates is None:
            raise RuntimeError('Cannot observe before planning')
        n = len(self.estimated_rates)
        assert len(observed_row) == n and all((observed_row[i] == 0 for i in range(1, n) if i not in awake))
        denom = sum(observed_row[1:]) + sum((self.estimated_rates[i] for i in range(1, n) if i not in awake))
        proxy = delivered / max(1.0, denom)
        self.observed_service.append(round(min(1.0, proxy), 7))
        a = self.config.ewma_alpha
        for i in awake:
            self.estimated_rates[i] = (1 - a) * self.estimated_rates[i] + a * observed_row[i]
        self.last_awake = frozenset(awake)
        return self.observed_service[-1]
