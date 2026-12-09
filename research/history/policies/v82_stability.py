"""V82: service-stability screen of V81's relay-rotation proposals.

All decisions only access observed service ratios, present topology/battery,
finished traffic and past failures. Screening thresholds are derived on a
separate synthetic calibration split. They are NOT a statistical guarantee.
"""
from __future__ import annotations
from dataclasses import dataclass
from statistics import mean, pstdev
from v81_rotation import RiskConstrainedRelayRotation, RotationConfig
from v77_service import envelope
from v74_balancer import load_balance_metrics
from v73_faults import check_rooted_repair
from v80_safe_pareto import validate_calibration

@dataclass(frozen=True)
class StabilityConfig:
    retry_interval: int = 3
    lookback_rounds: int = 8
    low_service_cutoff: float = 0.75
    max_recent_bad_fraction: float = 0.4
    min_accepted_spacing: int = 3
    min_distress_service_gain: float = 0.2
    min_distress_energy_gain: float = 0.012
    max_projected_energy_increase: float = 0.005
    min_stress_delivery_ratio: float = 0.997
    max_parent_changes: int = 16
    horizon_rounds: int = 16

def validate_stability_risk(risk):
    if not isinstance(risk, dict):
        raise ValueError('V82 calibration required')
    keys = ('version', 'n_fault_topologies', 'service_budget_rounds', 'delivery_budget_fraction', 'calibrated_bad_pair_rate', 'risk_rate_wilson_upper')
    if any((k not in risk for k in keys)):
        raise ValueError('Incomplete V82 stability calibration')
    if risk['version'] != 'V82' or risk['n_fault_topologies'] < 10:
        raise ValueError('Invalid V82 sample')
    if not 0 <= risk['service_budget_rounds'] <= 1.0:
        raise ValueError('Invalid service budget')
    if not 0 <= risk['delivery_budget_fraction'] <= 0.05:
        raise ValueError('Invalid delivery budget')
    if not 0 <= risk['calibrated_bad_pair_rate'] <= 1:
        raise ValueError('Invalid frequency')
    return True

def history_instability(service_history, lookback=8, cutoff=0.75):
    """Observed instability (fraction of low-service rounds and volatility)."""
    observed = list(service_history[-lookback:])
    if not observed:
        return {'n': 0, 'low_fraction': 0.0, 'volatility': 0.0, 'trailing_bad': 0, 'mean': 1.0}
    for value in observed:
        if not 0 <= value <= 1:
            raise ValueError('Service fraction outside [0,1]')
    trailing = 0
    for value in reversed(observed):
        if value < cutoff:
            trailing += 1
        else:
            break
    return {'n': len(observed), 'low_fraction': sum((x < cutoff for x in observed)) / len(observed), 'volatility': pstdev(observed) if len(observed) > 1 else 0.0, 'trailing_bad': trailing, 'mean': mean(observed)}

class ServiceStabilityRotation:
    """Layered V81 candidate generator + calibrated service stability screen.

    Rejections restore the *entire* V81 proposal generator state. In
    particular, rejected routes do not consume cooldown or relay-usage budget.
    """

    def __init__(self, seed, config=None, v81_risk=None, stability_risk=None):
        validate_calibration(v81_risk)
        validate_stability_risk(stability_risk)
        self.config = config or StabilityConfig()
        self.risk = stability_risk.copy()
        self.inner = RiskConstrainedRelayRotation(seed, RotationConfig(), v81_risk)
        self.last_accepted_round = -10000
        self.stats = {'accepted': 0, 'reject_service_stability': 0, 'reject_spacing': 0}

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        missing = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'v82_no_safe_rotation'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**missing, 'reason': 'invalid_baseline'})
        if round_idx - self.last_accepted_round < cfg.min_accepted_spacing:
            self.stats['reject_spacing'] += 1
            return (baseline, {**missing, 'reason': 'v82_spacing_guard'})
        snaps = {name: self.inner._snapshot(p) for name, p in self.inner.sources.items()}
        old_stats = self.inner.stats.copy()
        candidate, info = self.inner.choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        if not info.get('accepted') or candidate == baseline:
            return (baseline, {**info, 'accepted': False, 'changed_nodes': 0, 'reason': 'v82_v81_proposer_' + info.get('reason', 'reject')})

        def rollback():
            for key, planner in self.inner.sources.items():
                self.inner._restore(planner, snaps[key])
            self.inner.stats.clear()
            self.inner.stats.update(old_stats)
        recent = history_instability(service_history, cfg.lookback_rounds, cfg.low_service_cutoff)
        base_env = envelope(net, baseline, battery, history, cfg.horizon_rounds)
        alt_env = envelope(net, candidate, battery, history, cfg.horizon_rounds)
        service_losses = [base_env[k]['service_rounds'] - alt_env[k]['service_rounds'] for k in base_env]
        delivery_losses = [1 - alt_env[k]['delivered'] / max(1e-09, base_env[k]['delivered']) for k in base_env]
        max_loss = max(0.0, max(service_losses))
        max_delivery = max(0.0, max(delivery_losses))
        base_e = load_balance_metrics(net, baseline, battery, history, model, calibration)['total_mj_round']
        alt_e = load_balance_metrics(net, candidate, battery, history, model, calibration)['total_mj_round']
        energy_gain = 1 - alt_e / max(1e-09, base_e)
        best_service = min((alt_env[k]['service_rounds'] - base_env[k]['service_rounds'] for k in base_env))
        changed = sum((candidate.get(i) != baseline.get(i) for i in range(1, len(battery))))
        unstable = recent['n'] >= 4 and recent['low_fraction'] > cfg.max_recent_bad_fraction
        dist_ok = not unstable or (best_service >= cfg.min_distress_service_gain and energy_gain >= cfg.min_distress_energy_gain)
        cap = self.risk['service_budget_rounds']
        delivery_cap = min(self.risk['delivery_budget_fraction'], 1 - cfg.min_stress_delivery_ratio)
        allowed = check_rooted_repair(net, candidate, battery) and 0 < changed <= cfg.max_parent_changes and (max_loss <= cap + 1e-12) and (max_delivery <= delivery_cap + 1e-12) and (energy_gain >= -cfg.max_projected_energy_increase) and dist_ok
        diag = {'predicted_worst_service_loss_rounds': round(max_loss, 6), 'predicted_worst_delivery_loss_fraction': round(max_delivery, 6), 'predicted_energy_gain': round(energy_gain, 6), 'calibrated_service_budget': cap, 'calibrated_delivery_budget': delivery_cap, 'recent_low_service_fraction': round(recent['low_fraction'], 6), 'recent_service_volatility': round(recent['volatility'], 6), 'unstable_service': unstable}
        if not allowed:
            rollback()
            self.stats['reject_service_stability'] += 1
            return (baseline, {**missing, **diag, 'reason': 'v82_stability_guard_reject', 'alternatives': info.get('alternatives', 0)})
        self.last_accepted_round = round_idx
        self.stats['accepted'] += 1
        return (candidate, {**info, **diag, 'accepted': True, 'changed_nodes': changed, 'reason': 'v82_stability_screen_approved'})
