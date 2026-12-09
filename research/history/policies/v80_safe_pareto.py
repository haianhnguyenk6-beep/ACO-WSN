"""V80: Pareto screening using a *pre-fitted* empirical risk budget.

The budget is estimated on topology-disjoint calibration trajectories. It is a
heuristic risk screening rule, NOT a conditional-coverage/conformal guarantee.
Only current battery, completed traffic and observed faults enter choose().
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from v79_explorer import RecoveryAwareExplorer, ExplorationConfig
from v74_balancer import load_balance_metrics
from v77_service import envelope, robust_service_guard
from v73_faults import check_rooted_repair

@dataclass(frozen=True)
class ParetoConfig(ExplorationConfig):
    max_energy_increase_for_service: float = 0.001
    min_projected_service_gain_for_energy_trade: float = 0.01
    max_projected_service_loss: float = 0.13
    min_stress_delivered_ratio: float = 0.998
    max_stress_service_loss: float = 0.15

def validate_calibration(risk):
    if not isinstance(risk, dict):
        raise ValueError('V80 calibration is required')
    required = ('max_virtual_loss', 'min_energy_gain', 'risk_rate_wilson_upper', 'service_loss_quantile_rounds', 'packet_loss_quantile_fraction', 'n_fault_topologies')
    if any((k not in risk for k in required)):
        raise ValueError('Incomplete risk calibration')
    if not 0 <= risk['max_virtual_loss'] <= 0.13:
        raise ValueError('Invalid risk bound')
    if not 0 <= risk['min_energy_gain'] <= 0.1:
        raise ValueError('Invalid energy threshold')
    if not 0 <= risk['risk_rate_wilson_upper'] <= 1:
        raise ValueError('Invalid empirical risk')
    if risk['n_fault_topologies'] < 5:
        raise ValueError('Insufficient calibration networks')
    return True

class CalibratedParetoShield:

    def __init__(self, seed, config=None, risk_calibration=None):
        self.config = config or ParetoConfig()
        validate_calibration(risk_calibration)
        self.risk = risk_calibration.copy()
        self.inner = RecoveryAwareExplorer(seed, self.config)
        self.stats = {'accepted': 0, 'rejected_calibrated_risk': 0, 'rejected_pareto': 0}

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {'accepted': False, 'changed_nodes': 0, 'reason': 'invalid_baseline', 'alternatives': 0, 'pareto_candidates': 0})
        previous = self.inner.generator.last_accept
        usage = dict(self.inner.generator.relay_usage)
        candidate, info = self.inner.choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        if not info['accepted']:
            return (baseline, info)
        cfg = self.config
        base = load_balance_metrics(net, baseline, battery, history, model, calibration)
        alt = load_balance_metrics(net, candidate, battery, history, model, calibration)
        base_env = envelope(net, baseline, battery, history, cfg.horizon_rounds)
        alt_env = envelope(net, candidate, battery, history, cfg.horizon_rounds)
        ok, min_delivered, max_loss = robust_service_guard(base_env, alt_env, cfg)
        energy_gain = 1 - alt['total_mj_round'] / max(1e-09, base['total_mj_round'])
        service_delta = alt_env['observed']['service_rounds'] - base_env['observed']['service_rounds']
        virtual_loss = max(0.0, info['worst_virtual_fraction_loss'])
        calib_cap = self.risk['max_virtual_loss']
        qualifies_energy = energy_gain >= self.risk['min_energy_gain'] and service_delta >= -cfg.max_projected_service_loss
        qualifies_service = service_delta >= cfg.min_projected_service_gain_for_energy_trade and energy_gain >= -cfg.max_energy_increase_for_service
        calibrated_safe = virtual_loss <= calib_cap + 1e-12 and ok and (min_delivered + 1e-12 >= cfg.min_stress_delivered_ratio)
        diagnostic = {'calibrated_budget': round(calib_cap, 6), 'calibrated_energy_floor': self.risk['min_energy_gain'], 'predicted_energy_gain': round(energy_gain, 6), 'surrogate_service_delta': round(service_delta, 6), 'min_stress_delivery_ratio': round(min_delivered, 6), 'max_stress_service_loss': round(max_loss, 6), 'calibration_risk_upper': self.risk['risk_rate_wilson_upper']}
        if not calibrated_safe or not (qualifies_energy or qualifies_service):
            self.inner.generator.last_accept = previous
            self.inner.generator.relay_usage.clear()
            self.inner.generator.relay_usage.update(usage)
            reason = 'calibrated_risk_reject' if not calibrated_safe else 'pareto_service_energy_reject'
            self.stats['rejected_calibrated_risk' if not calibrated_safe else 'rejected_pareto'] += 1
            return (baseline, {**info, **diagnostic, 'accepted': False, 'changed_nodes': 0, 'reason': reason})
        self.stats['accepted'] += 1
        return (candidate, {**info, **diagnostic, 'reason': 'v80_calibrated_pareto_approved'})
