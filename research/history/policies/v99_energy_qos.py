"""V99 causal energy/QoS budget arbitration atop frozen V98 source agents.

V99 is not a measured hardware controller. Its policy sees only past awake offers,
completed delivery and current battery. The environment alone holds latent
sleeping demand and future fault schedule. This governor does not edit pheromone.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import sqrt
from v98_multiagent import QoSMultiAgentACO, MultiAgentConfig
from v97_predictive_qos import PredictiveTrafficQoSACO
from v94_activation import SENSING_COST_MJ

@dataclass(frozen=True)
class EnergyQoSConfig(MultiAgentConfig):
    min_qos_for_sleep: float = 0.845
    max_coord_suppression: float = 0.03
    max_round_duty_fraction: float = 0.14
    source_risk_cap: float = 0.49
    energy_saving_horizon: int = 6
    packet_opportunity_penalty: float = 0.019
    high_source_risk_limit: float = 0.48
    max_forecast_suppression: float = 0.03
    qos_stability_window: int = 5
    energy_min_net_reward_mj: float = 0.002
    energy_penalty_risk_weight: float = 0.015
    energy_guard_window: int = 5
    observed_service_floor: float = 0.83
    dynamic_suppression_relaxation: float = 0.2
    density_penalty: float = 0.008

class EnergyBudgetQoSACO(QoSMultiAgentACO):
    """Two-budget governor: source loss + positive sensing-energy opportunity.

    Candidate sensors must already be nominated by inherited coverage-aware
    proposer. Final V97/V96 guard is always applied. Decisions are causal and
    deterministic, use exact awake-only source samples, reject unobserved sources.
    """

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or EnergyQoSConfig(), *risks)
        self.energy_budget_admits = 0
        self.energy_budget_rejects = 0
        self.energy_budget_expected_saving_mj = 0.0
        self.energy_budget_diag = []

    def guard_duty(self, net, battery, tree, history, proposed_awake, already_counted=False):
        self._init_estimates(history, len(battery))
        alive = {i for i in range(1, len(battery)) if battery[i] > 1e-12}
        candidate = set(proposed_awake) & alive
        forecast = self.forecast_rates(alive)
        recent = self.observed_service[-self.config.energy_guard_window:]
        mean = sum(recent) / len(recent) if recent else 0.0
        std = sqrt(sum(((x - mean) ** 2 for x in recent)) / len(recent)) if len(recent) >= 2 else 0.0
        min_service = min(recent) if recent else 0.0
        fault_recent = self._duty_round - self.last_fault_round <= self.config.qos_wake_after_fault
        veto = len(recent) < self.config.energy_guard_window or fault_recent or min_service < self.config.observed_service_floor or (mean - std < self.config.min_qos_for_sleep)
        chosen = set(alive)
        budget = 0.0
        used = 0.0
        estimated_energy = 0.0
        admitted = 0
        total_rate = sum(forecast.values())
        if not veto:
            density = max(0.0, len(alive) - 24) / 12.0
            cap = max(0.0, self.config.max_coord_suppression * (1.0 - self.config.density_penalty * density))
            cap *= max(0.2, min(1.0, (mean - self.config.observed_service_floor) / max(1e-09, 1.0 - self.config.observed_service_floor) + self.config.dynamic_suppression_relaxation))
            budget = cap * max(total_rate, 1e-12)
            ceiling = int(len(alive) * self.config.max_round_duty_fraction)
            options = []
            for i in alive - candidate:
                observations = len(self.awake_demand_samples.get(i, ()))
                debt = self.sleep_debt.get(i, 0.0)
                risk = forecast[i]
                saved = SENSING_COST_MJ * self.config.energy_saving_horizon
                opportunity = self.config.packet_opportunity_penalty * risk
                net_value = saved - opportunity - self.config.energy_penalty_risk_weight * std * risk - self.config.max_sleep_debt_weight * debt
                options.append((net_value, i, observations, risk))
            for net_value, i, observations, risk in sorted(options, key=lambda x: (-x[0], x[1])):
                if len(alive - chosen) >= ceiling or net_value < self.config.energy_min_net_reward_mj or observations < self.config.prediction_min_samples or (risk > self.config.source_risk_cap) or (used + risk > budget + 1e-12):
                    continue
                chosen.remove(i)
                used += risk
                estimated_energy += net_value
                admitted += 1
        if already_counted:
            for i in chosen - candidate & alive:
                n = self.slept_counts.get(i, 0)
                if n <= 1:
                    self.slept_counts.pop(i, None)
                else:
                    self.slept_counts[i] = n - 1
        awake, diag = PredictiveTrafficQoSACO.guard_duty(self, net, battery, tree, history, chosen, already_counted)
        actual = set(alive) - set(awake)
        wakes = len(chosen - candidate & alive)
        self.arbiter_wakes += wakes
        self.arbiter_rounds += bool(alive - candidate)
        self.arbiter_duty_proposals += len(alive - candidate)
        reason = 'service_or_fault_veto' if veto else 'two_budget_energy_qos'
        self.arbiter_reasons[reason] = self.arbiter_reasons.get(reason, 0) + 1
        self.energy_budget_admits += len(actual)
        self.energy_budget_rejects += len(alive - candidate) - len(actual)
        self.energy_budget_expected_saving_mj += estimated_energy
        info = {'v99_energy_budget_veto': bool(veto), 'v99_energy_budget_loss_cap': round(budget, 8), 'v99_energy_budget_loss_used': round(used, 8), 'v99_energy_budget_candidate_count': len(alive - candidate), 'v99_energy_budget_admitted': len(actual), 'v99_energy_budget_wakes': wakes, 'v99_energy_budget_utility_mj': round(estimated_energy, 8), 'v99_energy_budget_causal': 'past_observed_awake_sources_and_QoS_only', 'v98_qos_veto': bool(veto), 'v98_candidate_sleep': len(alive - candidate), 'v98_admitted_sleep': len(actual), 'v98_coordinator_wakes': wakes, 'v98_cumulative_wakes': self.arbiter_wakes, 'v98_coordination_reason': reason}
        diag.update(info)
        self.last_guard = diag
        self.arbiter_traces.append(info)
        self.energy_budget_diag.append(info)
        return (awake, diag)
