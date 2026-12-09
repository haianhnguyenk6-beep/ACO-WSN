"""V98 causal multi-agent arbitration: route ACO, sensing duty planner, QoS/coverage shield.

The route agent is the inherited V97 ACO.  The sensing agent proposes V94
activation; V97 estimates source demand.  This coordinator accepts only a
*subset of sleeping proposals* after source-risk, service-debt and energy
opportunity-cost votes. All rejected proposals are woken before the inherited
strict coverage, battery, fairness and forecast guards are applied.

No current/future hidden sleeping offers or future fault schedule reach policy.
The confidence proxy is heuristic, not a calibrated prediction interval.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import sqrt
from v97_predictive_qos import PredictiveQoSConfig, PredictiveTrafficQoSACO
from v94_activation import SENSING_COST_MJ

@dataclass(frozen=True)
class MultiAgentConfig(PredictiveQoSConfig):
    coordinator_window: int = 5
    min_qos_for_sleep: float = 0.865
    service_guard_margin: float = 0.07
    source_risk_cap: float = 0.51
    max_coord_suppression: float = 0.02
    energy_saving_horizon: int = 5
    packet_opportunity_penalty: float = 0.021
    max_sleep_debt_weight: float = 0.26
    strict_connected_coverage_fraction: float = 0.99
    max_round_duty_fraction: float = 0.1

class QoSMultiAgentACO(PredictiveTrafficQoSACO):
    """Causal wake-only arbitration; inherits all V69–V97 routing shields."""

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or MultiAgentConfig(), *risks)
        self.arbiter_wakes = 0
        self.arbiter_rounds = 0
        self.arbiter_duty_proposals = 0
        self.arbiter_reasons = {}
        self.arbiter_traces = []

    def guard_duty(self, net, battery, tree, history, proposed_awake, already_counted=False):
        self._init_estimates(history, len(battery))
        alive = {i for i in range(1, len(battery)) if battery[i] > 1e-12}
        proposed = set(proposed_awake) & alive
        forecast = self.forecast_rates(alive)
        recent = self.observed_service[-self.config.coordinator_window:]
        uncertainty = 0.0 if len(recent) < 2 else sqrt(sum(((x - sum(recent) / len(recent)) ** 2 for x in recent)) / len(recent))
        service_level = min(recent) if recent else 0.0
        qos_risk = not recent or service_level < self.config.min_qos_for_sleep or sum(recent) / len(recent) - uncertainty < self.config.min_qos_for_sleep
        fault_recent = self._duty_round - self.last_fault_round <= self.config.qos_wake_after_fault
        if qos_risk or fault_recent:
            chosen = set(alive)
            reason = 'qos_or_fault_veto'
        else:
            total = sum(forecast.values())
            allowed_loss = self.config.max_coord_suppression * max(total, 1e-12)
            max_sleep = int(len(alive) * self.config.max_round_duty_fraction)
            chosen = set(alive)
            nominated = alive - proposed
            scored = []
            for i in nominated:
                observations = len(self.awake_demand_samples.get(i, ()))
                debt = self.sleep_debt.get(i, 0.0)
                expected_gain = SENSING_COST_MJ * self.config.energy_saving_horizon - forecast[i] * self.config.packet_opportunity_penalty
                score = expected_gain - self.config.max_sleep_debt_weight * debt
                scored.append((score, i, observations))
            lost = 0.0
            sleepers = 0
            for score, i, nobs in sorted(scored, key=lambda z: (-z[0], z[1])):
                if score <= 0 or forecast[i] > self.config.source_risk_cap or nobs < self.config.prediction_min_samples or (lost + forecast[i] > allowed_loss + 1e-12) or (sleepers >= max_sleep):
                    continue
                chosen.discard(i)
                lost += forecast[i]
                sleepers += 1
            reason = 'bounded_multiagent_admission'
        coordinator_wakes = len(chosen - proposed & alive)
        if already_counted:
            for i in chosen - proposed & alive:
                n = self.slept_counts.get(i, 0)
                if n <= 1:
                    self.slept_counts.pop(i, None)
                else:
                    self.slept_counts[i] = n - 1
        awake, diag = super().guard_duty(net, battery, tree, history, chosen, already_counted)
        self.arbiter_wakes += coordinator_wakes
        self.arbiter_rounds += int(bool(alive - proposed))
        self.arbiter_duty_proposals += len(alive - proposed)
        self.arbiter_reasons[reason] = self.arbiter_reasons.get(reason, 0) + 1
        d = {'v98_agent_route': 'inherited_v97_causal_aco', 'v98_agent_duty': 'v94_redundant_coverage_scheduling', 'v98_agent_qos': 'forecast_service_energy_arbitration', 'v98_qos_veto': bool(qos_risk or fault_recent), 'v98_qos_observed_min': round(service_level, 7), 'v98_qos_observed_std': round(uncertainty, 7), 'v98_candidate_sleep': len(alive - proposed), 'v98_admitted_sleep': len(alive - set(awake)), 'v98_coordinator_wakes': coordinator_wakes, 'v98_cumulative_wakes': self.arbiter_wakes, 'v98_coordination_reason': reason}
        diag.update(d)
        self.last_guard = diag
        self.arbiter_traces.append(d)
        return (awake, diag)
