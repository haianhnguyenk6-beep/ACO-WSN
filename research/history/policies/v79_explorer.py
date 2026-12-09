"""V79: budgeted counterfactual recovery-aware exploration.

IMPORTANT: safety checks are proxies using only current state and completed
observations. No packet-delivery, lifetime or real-radio guarantees are given.
"""
from dataclasses import dataclass
from v77_service import ServiceConfig, ServiceConstrainedACO, envelope
from v78_recovery import choose_virtual_relays, virtual_relay_fractions, failure_guard
from v74_balancer import load_balance_metrics
from v73_faults import check_rooted_repair

@dataclass(frozen=True)
class ExplorationConfig(ServiceConfig):
    ants: int = 9
    iterations: int = 4
    min_stress_delivered_ratio: float = 0.985
    max_stress_service_loss: float = 0.65
    min_mean_energy_gain: float = 0.0001
    min_service_gain: float = 0.001
    max_energy_ratio: float = 1.02
    max_forecast_ratio: float = 1.03
    max_reserve_loss: float = 0.05
    max_pressure_increase: float = 0.03
    min_energy_gain_for_exploration: float = 0.001
    base_virtual_loss_budget: float = 0.085
    max_virtual_loss_budget: float = 0.13
    added_budget_per_energy_gain: float = 0.5
    distress_virtual_loss_budget: float = 0.03
    observed_service_window: int = 6
    distress_bad_rounds: int = 2
    min_distress_service_gain: float = 0.005
    virtual_relays: int = 5

class RecoveryAwareExplorer:

    def __init__(self, seed, config: ExplorationConfig | None=None):
        self.config = config or ExplorationConfig()
        self.generator = ServiceConstrainedACO(seed, self.config)
        self.stats = {'accepted': 0, 'rejected_risk': 0, 'rejected_gain': 0, 'rejected_distress': 0}

    def _reject(self, baseline, info, previous, last_usage, reason, **diagnostics):
        self.generator.last_accept = previous
        self.generator.relay_usage.clear()
        self.generator.relay_usage.update(last_usage)
        return (baseline, {**info, 'accepted': False, 'changed_nodes': 0, 'reason': reason, **diagnostics})

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'invalid_baseline'})
        old_last = self.generator.last_accept
        old_usage = dict(self.generator.relay_usage)
        tree, info = self.generator.choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults)
        if not info['accepted']:
            return (baseline, info)
        before = load_balance_metrics(net, baseline, battery, history, model, calibration)
        after = load_balance_metrics(net, tree, battery, history, model, calibration)
        gain = 1 - after['total_mj_round'] / max(1e-12, before['total_mj_round'])
        base_env = envelope(net, baseline, battery, history, cfg.horizon_rounds)
        alt_env = envelope(net, tree, battery, history, cfg.horizon_rounds)
        service_gain = (alt_env['observed']['service_rounds'] - base_env['observed']['service_rounds']) / max(1.0, base_env['observed']['service_rounds'])
        if gain < cfg.min_energy_gain_for_exploration and service_gain < cfg.min_service_gain:
            self.stats['rejected_gain'] += 1
            return self._reject(baseline, info, old_last, old_usage, 'no_material_gain', predicted_energy_gain=round(gain, 6))
        selected = choose_virtual_relays(net, battery, baseline, tree, cfg.virtual_relays)
        original = virtual_relay_fractions(net, baseline, battery, history, selected)
        alternative = virtual_relay_fractions(net, tree, battery, history, selected)
        recent = service_history[-cfg.observed_service_window:]
        bad_streak = 0
        for fraction in reversed(recent):
            if fraction < 0.75:
                bad_streak += 1
            else:
                break
        distress = bad_streak >= cfg.distress_bad_rounds
        budget = cfg.distress_virtual_loss_budget if distress else min(cfg.max_virtual_loss_budget, cfg.base_virtual_loss_budget + max(0.0, gain) * cfg.added_budget_per_energy_gain)
        safe, worst = failure_guard(original, alternative, budget)
        detail = {'worst_virtual_fraction_loss': round(max(0.0, worst), 6), 'virtual_loss_budget': round(budget, 6), 'predicted_energy_gain': round(gain, 6), 'predicted_service_gain': round(service_gain, 6), 'trailing_low_service': bad_streak, 'tested_virtual_relays': list(selected)}
        if not safe:
            self.stats['rejected_risk'] += 1
            return self._reject(baseline, info, old_last, old_usage, 'budgeted_virtual_fault_reject', **detail)
        if distress and service_gain < cfg.min_distress_service_gain:
            self.stats['rejected_distress'] += 1
            return self._reject(baseline, info, old_last, old_usage, 'observed_service_debt_guard', **detail)
        self.stats['accepted'] += 1
        return (tree, {**info, 'reason': 'v79_conditional_exploration_approved', **detail})
