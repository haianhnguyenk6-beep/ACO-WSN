"""V88: energy-constrained multi-horizon ACO with service continuity guard.

Each hypothetical horizon uses only previously observed packet rates, current
node battery, and current topology. This is a heuristic, NOT a certified
probability of delivery or a physical network reliability guarantee.
"""
from __future__ import annotations
from dataclasses import dataclass
from v84_conditional import context_of, validate_conditional_calibration
from v73_faults import check_rooted_repair
from v74_balancer import load_balance_metrics
from v77_service import envelope, stress_rates
from v69_data import energy_from_rates
from v78_recovery import choose_virtual_relays, virtual_relay_fractions, failure_guard
from v85_generator import context_candidates
from v86_service_gain import ServiceGainConfig, recovery_candidates

@dataclass(frozen=True)
class EnergyServiceConfig(ServiceGainConfig):
    horizons: tuple = (6, 12, 20)
    max_evaluated: int = 6
    min_energy_saving: float = 0.0004
    min_weighted_service_gain: float = 0.09
    max_mean_service_loss: float = 0.48
    min_horizon_delivery_ratio: float = 0.995
    max_extra_virtual_loss: float = 0.035
    horizon_weights: tuple = (0.2, 0.35, 0.45)
    service_gain_weight: float = 0.024
    first_collapse_weight: float = 0.006
    max_observed_energy_ratio: float = 1.0007
    max_stress_energy_ratio: float = 1.004
    min_stress_energy_gain: float = 0.0008
    service_premium_required: float = 0.2
    max_service_premium_energy_ratio: float = 1.001
    energy_stress_weight: float = 0.35

def multihorizon_forecast(net, tree, battery, history, horizons):
    """Deterministic surrogate from past-estimated emission rates; not oracle."""
    if tuple(sorted(set(horizons))) != tuple(horizons) or not all((1 <= x <= 60 for x in horizons)):
        raise ValueError('Horizons must be strictly increasing, unique and in 1..60')
    return {str(h): envelope(net, tree, battery, history, h) for h in horizons}

def forecast_delta(before, after, horizons, weights):
    """Evaluate expected service gains AND worst demand-stress regression."""
    if len(horizons) != len(weights) or any((w <= 0 for w in weights)):
        raise ValueError('Invalid horizon weights')
    wsum = sum(weights)
    service_gain = collapse_gain = worst_loss = 0.0
    min_packet_ratio = float('inf')
    detail = {}
    for h, w in zip(horizons, weights):
        b = before[str(h)]
        a = after[str(h)]
        local_gain = a['observed']['service_rounds'] - b['observed']['service_rounds']
        collapse = a['observed']['first_3low'] - b['observed']['first_3low']
        ratio = min((a[k]['delivered'] / max(1e-09, b[k]['delivered']) for k in b))
        loss = max(0.0, max((b[k]['service_rounds'] - a[k]['service_rounds'] for k in b)))
        service_gain += w * local_gain
        collapse_gain += w * collapse
        worst_loss = max(worst_loss, loss)
        min_packet_ratio = min(min_packet_ratio, ratio)
        detail[str(h)] = {'service_gain': round(local_gain, 7), 'first_3low_gain': collapse, 'min_delivery_ratio': round(ratio, 7), 'worst_service_loss': round(loss, 7)}
    return {'weighted_service_gain': service_gain / wsum, 'weighted_first_collapse_gain': collapse_gain / wsum, 'worst_service_loss': worst_loss, 'min_delivery_ratio': min_packet_ratio, 'horizons': detail}

def stress_energy_ratios(net, baseline, tree, history):
    """Predicted energy for four *history-derived* traffic stresses; no future labels.

    This is a demand-weighted one-round radio proxy; true consumption is
    assessed separately by the paired packet-level simulator.
    """
    scenarios = stress_rates(history, len(net.batteries))
    values = {}
    for name, rates in scenarios.items():
        before = sum(energy_from_rates(net, baseline, rates))
        after = sum(energy_from_rates(net, tree, rates))
        values[name] = after / max(1e-12, before)
    return values

class EnergyServiceACO:
    """Energy/service ACO using only observed history and frozen calibration."""

    def __init__(self, seed, config=None, v84_risk=None, v85_risk=None, v86_risk=None, v87_risk=None, v88_risk=None):
        validate_conditional_calibration(v84_risk)
        for name, obj in (('V85', v85_risk), ('V86', v86_risk)):
            if not isinstance(obj, dict) or obj.get('version') != name or (not 0.5 <= obj.get('risk_scale', 0) <= 1.0):
                raise ValueError('Missing prior calibration ' + name)
        if v87_risk is not None and (v87_risk.get('version') != 'V87' or not 0.5 <= v87_risk.get('risk_scale', 0) <= 1.0):
            raise ValueError('Invalid V87 independent calibration')
        self.seed = int(seed)
        if v88_risk is not None and (v88_risk.get('version') != 'V88' or not 0.5 <= v88_risk.get('risk_scale', 0) <= 1.0):
            raise ValueError('Invalid V88 independent calibration')
        self.config = config or EnergyServiceConfig()
        if len(self.config.horizons) != len(self.config.horizon_weights):
            raise ValueError('Horizon weights mismatch')
        self.v84_risk = v84_risk
        self.scale = min(v85_risk['risk_scale'], v86_risk['risk_scale']) * (1.0 if v87_risk is None else v87_risk['risk_scale']) * (1.0 if v88_risk is None else v88_risk['risk_scale'])
        self.pheromone = {}
        self.last_accept = -100000
        self.stats = {'proposed': 0, 'evaluated': 0, 'accepted': 0, 'rejected': 0}

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        empty = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'v88_no_accepted_candidate'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**empty, 'reason': 'invalid_baseline'})
        if round_idx - self.last_accept < cfg.min_gap_rounds:
            return (baseline, {**empty, 'reason': 'v88_spacing'})
        context, cv, distress = context_of(history, service_history, cfg.context_cv_cutoff)
        caps = self.v84_risk['contexts'][context]
        proposals = context_candidates(net, battery, baseline, history, service_history, self.seed, round_idx, self.pheromone, cfg)
        proposals += recovery_candidates(net, battery, baseline, history, self.seed, round_idx, self.pheromone, cfg)
        unique = {}
        for tree, mode in proposals:
            if check_rooted_repair(net, tree, battery):
                unique.setdefault(tuple(sorted(tree.items())), (tree, mode))
        self.stats['proposed'] += len(unique)
        if not unique:
            return (baseline, {**empty, 'reason': 'v88_no_rooted_candidate'})
        base_energy = load_balance_metrics(net, baseline, battery, history, model, calibration)['total_mj_round']
        ranked = []
        for tree, mode in unique.values():
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if not 0 < changed <= cfg.max_changed_parents:
                continue
            cost = load_balance_metrics(net, tree, battery, history, model, calibration)['total_mj_round']
            energy_gain = 1.0 - cost / max(1e-12, base_energy)
            if energy_gain < -cfg.max_energy_increase:
                continue
            ranked.append((energy_gain, changed, tree, mode))
        ranked.sort(key=lambda x: (-x[0], x[1], x[3]))
        ranked = ranked[:cfg.max_evaluated]
        if not ranked:
            return (baseline, {**empty, 'alternatives': len(unique), 'reason': 'v88_energy_guard'})
        before = multihorizon_forecast(net, baseline, battery, history, cfg.horizons)
        accepted = []
        for gain, changed, tree, mode in ranked:
            self.stats['evaluated'] += 1
            after = multihorizon_forecast(net, tree, battery, history, cfg.horizons)
            metrics = forecast_delta(before, after, cfg.horizons, cfg.horizon_weights)
            relays = choose_virtual_relays(net, battery, baseline, tree, cfg.virtual_relays)
            b = virtual_relay_fractions(net, baseline, battery, history, relays)
            a = virtual_relay_fractions(net, tree, battery, history, relays)
            _, virtual_loss = failure_guard(b, a, float('inf'))
            virtual_loss = max(0.0, virtual_loss)
            vcap = min(cfg.max_extra_virtual_loss, caps['virtual_loss_cap'] * self.scale)
            if distress:
                vcap *= 0.7
            good = virtual_loss <= vcap + 1e-12 and metrics['worst_service_loss'] <= cfg.max_mean_service_loss * self.scale + 1e-12 and (metrics['min_delivery_ratio'] >= cfg.min_horizon_delivery_ratio - 1e-12) and (gain >= cfg.min_energy_saving or metrics['weighted_service_gain'] >= cfg.min_weighted_service_gain) and (not distress or metrics['weighted_service_gain'] >= 0)
            er = stress_energy_ratios(net, baseline, tree, history)
            worst_energy = max(er.values())
            observed_energy = er['observed']
            avg_energy = sum(er.values()) / len(er)
            strong_service = metrics['weighted_service_gain'] >= cfg.service_premium_required and metrics['weighted_first_collapse_gain'] >= 0.0
            premium = cfg.max_service_premium_energy_ratio * self.scale + (1.0 - self.scale)
            energy_ok = observed_energy <= cfg.max_observed_energy_ratio + 1e-12 and worst_energy <= cfg.max_stress_energy_ratio + 1e-12 and (avg_energy <= 1.0 - cfg.min_stress_energy_gain or (strong_service and avg_energy <= premium))
            if not (good and energy_ok):
                continue
            score = cfg.service_gain_weight * metrics['weighted_service_gain'] + cfg.first_collapse_weight * metrics['weighted_first_collapse_gain'] + 2.3 * gain - 0.12 * virtual_loss - 0.0006 * changed + cfg.energy_stress_weight * (1.0 - avg_energy)
            accepted.append((score, tree, mode, changed, gain, metrics, virtual_loss, vcap, er))
        if not accepted:
            self.stats['rejected'] += 1
            return (baseline, {**empty, 'alternatives': len(unique), 'pareto_candidates': len(ranked), 'reason': 'v88_energy_service_guard'})
        accepted.sort(key=lambda x: (-x[0], x[3], x[2]))
        _, tree, mode, changed, gain, metrics, vl, vcap, er = accepted[0]
        for edge in list(self.pheromone):
            self.pheromone[edge] = max(0.5, self.pheromone[edge] * (1.0 - cfg.pheromone_evaporation))
        for edge in tree.items():
            self.pheromone[edge] = min(3.0, self.pheromone.get(edge, 1.0) + cfg.pheromone_reward)
        self.last_accept = round_idx
        self.stats['accepted'] += 1
        return (tree, {'accepted': True, 'changed_nodes': changed, 'alternatives': len(unique), 'pareto_candidates': len(ranked), 'reason': 'v88_energy_service_accepted', 'candidate_generation_mode': mode, 'observed_context': context, 'predicted_energy_gain': round(gain, 7), 'predicted_service_gain_rounds': round(metrics['weighted_service_gain'], 7), 'predicted_worst_service_loss_rounds': round(metrics['worst_service_loss'], 7), 'predicted_stress_delivery_ratio': round(metrics['min_delivery_ratio'], 7), 'predicted_first_collapse_gain': round(metrics['weighted_first_collapse_gain'], 7), 'extra_virtual_relay_loss': round(vl, 7), 'calibrated_virtual_risk_cap': round(vcap, 7), 'horizon_predictions': metrics['horizons'], 'stress_energy_ratios': {k: round(v, 7) for k, v in er.items()}, 'worst_stress_energy_ratio': round(max(er.values()), 7)})
