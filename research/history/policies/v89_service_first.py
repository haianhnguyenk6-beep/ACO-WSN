"""V89 Service-First Pareto ACO: seeded, causal candidate synthesis and ranking.

Research simulator only. No guarantee of deployment reliability or lifetime extension.
All forecasts consume observed history and present physical state, never hidden events.
"""
from __future__ import annotations
from dataclasses import dataclass
import math, random
from v88_energy_service import EnergyServiceConfig, multihorizon_forecast, forecast_delta, stress_energy_ratios
from v84_conditional import context_of, validate_conditional_calibration
from v73_faults import check_rooted_repair
from v85_generator import context_candidates
from v86_service_gain import recovery_candidates
from v74_balancer import load_balance_metrics
from v78_recovery import choose_virtual_relays, virtual_relay_fractions, failure_guard
from v69_data import observed_rates, energy_from_rates

@dataclass(frozen=True)
class ServiceFirstConfig(EnergyServiceConfig):
    proposals: int = 13
    max_evaluated: int = 12
    max_changed_parents: int = 9
    min_energy_saving: float = 0.00025
    min_weighted_service_gain: float = 0.06
    max_mean_service_loss: float = 0.42
    max_extra_virtual_loss: float = 0.034
    min_horizon_delivery_ratio: float = 0.995
    max_observed_energy_ratio: float = 1.0006
    max_stress_energy_ratio: float = 1.0045
    min_stress_energy_gain: float = 0.00035
    service_premium_required: float = 0.12
    max_service_premium_energy_ratio: float = 1.0011
    first_collapse_weight: float = 0.016
    service_gain_weight: float = 0.065
    max_energy_increase: float = 0.002
    min_gap_rounds: int = 2
    pareto_service_weight: float = 0.05
    pareto_energy_weight: float = 2.4
    max_local_rewires: int = 16

def service_first_local_candidates(net, battery, baseline, history, seed, round_idx, cfg):
    """Generate diverse sparse, physically rooted rewires near relays with high pressure.

    Each local rewire uses existing neighboring links, not future observations.
    The baseline is the V69 route at the CURRENT step.
    """
    if not check_rooted_repair(net, baseline, battery):
        return []
    n = len(battery)
    rates = observed_rates(history, n)
    loads = energy_from_rates(net, baseline, rates)
    rng = random.Random(int(seed) * 77171 + int(round_idx) * 92821 + 89)
    ranked = sorted((i for i in range(1, n) if i in baseline and battery[i] > 1e-12), key=lambda i: (-loads[i] / max(0.25, battery[i]), -rates[i], i))
    proposals = []
    seen = {tuple(sorted(baseline.items()))}
    for i in ranked[:min(n, 12)]:
        choices = []
        for parent, length in net.edges[i].items():
            if parent == i or battery[parent] <= 1e-12 or parent == baseline.get(i):
                continue
            candidate = baseline.copy()
            candidate[i] = parent
            if not check_rooted_repair(net, candidate, battery):
                continue
            energy_factor = length / max(0.3, battery[parent]) if parent else 0.0
            choices.append((energy_factor, parent, candidate))
        choices.sort(key=lambda e: (e[0], e[1]))
        if len(choices) > 2:
            rng.shuffle(choices[1:])
        for _, _, tree in choices[:2]:
            key = tuple(sorted(tree.items()))
            if key not in seen:
                proposals.append((tree, 'service-first-local'))
                seen.add(key)
            if len(proposals) >= cfg.max_local_rewires:
                return proposals
    return proposals

class ServiceFirstParetoACO:
    """Paired prospective multi-horizon service-Pareto ranking; acceptance-only state."""

    def __init__(self, seed, config=None, v84_risk=None, v85_risk=None, v86_risk=None, v87_risk=None, v88_risk=None, v89_risk=None):
        validate_conditional_calibration(v84_risk)
        for name, obj in (('V85', v85_risk), ('V86', v86_risk), ('V87', v87_risk), ('V88', v88_risk)):
            if not isinstance(obj, dict) or obj.get('version') != name or (not 0.5 <= obj.get('risk_scale', 0) <= 1.0):
                raise ValueError('Missing prior calibration ' + name)
        if v89_risk is not None and (v89_risk.get('version') != 'V89' or not 0.5 <= v89_risk.get('risk_scale', 0) <= 1.0):
            raise ValueError('Invalid V89 calibration')
        self.seed = int(seed)
        self.config = config or ServiceFirstConfig()
        cfg = self.config
        if len(cfg.horizons) != len(cfg.horizon_weights) or any((h < 1 for h in cfg.horizons)) or cfg.max_evaluated < 1:
            raise ValueError('Invalid V89 horizon/evaluation configuration')
        self.v84_risk = v84_risk
        self.scale = min(v85_risk['risk_scale'], v86_risk['risk_scale']) * v87_risk['risk_scale'] * v88_risk['risk_scale'] * (1.0 if v89_risk is None else v89_risk['risk_scale'])
        self.pheromone = {}
        self.last_accept = -100000
        self.stats = {'proposed': 0, 'evaluated': 0, 'accepted': 0, 'rejected': 0}

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        empty = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'v89_no_candidate'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**empty, 'reason': 'invalid_baseline'})
        if round_idx - self.last_accept < cfg.min_gap_rounds:
            return (baseline, {**empty, 'reason': 'v89_spacing'})
        context, cv, distress = context_of(history, service_history, cfg.context_cv_cutoff)
        caps = self.v84_risk['contexts'][context]
        sources = context_candidates(net, battery, baseline, history, service_history, self.seed, round_idx, self.pheromone, cfg)
        sources += recovery_candidates(net, battery, baseline, history, self.seed, round_idx, self.pheromone, cfg)
        sources += service_first_local_candidates(net, battery, baseline, history, self.seed, round_idx, cfg)
        unique = {}
        for tree, mode in sources:
            if tree != baseline and check_rooted_repair(net, tree, battery):
                unique.setdefault(tuple(sorted(tree.items())), (tree, mode))
        self.stats['proposed'] += len(unique)
        if not unique:
            return (baseline, {**empty, 'reason': 'v89_no_rooted_candidate'})
        base_cost = load_balance_metrics(net, baseline, battery, history, model, calibration)['total_mj_round']
        ranked = []
        for tree, mode in unique.values():
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if not 0 < changed <= cfg.max_changed_parents:
                continue
            cost = load_balance_metrics(net, tree, battery, history, model, calibration)['total_mj_round']
            gain = 1.0 - cost / max(1e-12, base_cost)
            if gain < -cfg.max_energy_increase:
                continue
            impact = sum((1 for i in tree if tree[i] != baseline.get(i) and battery[i] < 3.0))
            priority = cfg.pareto_energy_weight * gain + 0.002 * impact - 0.00035 * changed
            ranked.append((priority, gain, changed, tree, mode))
        ranked.sort(key=lambda z: (-z[0], z[2], z[4], tuple(sorted(z[3].items()))))
        ranked = ranked[:cfg.max_evaluated]
        if not ranked:
            return (baseline, {**empty, 'alternatives': len(unique), 'reason': 'v89_energy_prescreen'})
        before = multihorizon_forecast(net, baseline, battery, history, cfg.horizons)
        eligible = []
        for priority, gain, changed, tree, mode in ranked:
            self.stats['evaluated'] += 1
            after = multihorizon_forecast(net, tree, battery, history, cfg.horizons)
            metrics = forecast_delta(before, after, cfg.horizons, cfg.horizon_weights)
            relays = choose_virtual_relays(net, battery, baseline, tree, cfg.virtual_relays)
            vb = virtual_relay_fractions(net, baseline, battery, history, relays)
            va = virtual_relay_fractions(net, tree, battery, history, relays)
            _, vl = failure_guard(vb, va, float('inf'))
            vl = max(0.0, vl)
            vcap = min(cfg.max_extra_virtual_loss, caps['virtual_loss_cap'] * self.scale)
            if distress:
                vcap *= 0.7
            if not (vl <= vcap + 1e-12 and metrics['worst_service_loss'] <= cfg.max_mean_service_loss * self.scale + 1e-12 and (metrics['min_delivery_ratio'] >= cfg.min_horizon_delivery_ratio - 1e-12) and (gain >= cfg.min_energy_saving or metrics['weighted_service_gain'] >= cfg.min_weighted_service_gain) and (not distress or metrics['weighted_service_gain'] >= 0)):
                continue
            er = stress_energy_ratios(net, baseline, tree, history)
            avg_e = sum(er.values()) / len(er)
            worst_e = max(er.values())
            strong_service = metrics['weighted_service_gain'] >= cfg.service_premium_required and metrics['weighted_first_collapse_gain'] >= 0
            premium = cfg.max_service_premium_energy_ratio * self.scale + (1.0 - self.scale)
            if not (er['observed'] <= cfg.max_observed_energy_ratio + 1e-12 and worst_e <= cfg.max_stress_energy_ratio + 1e-12 and (avg_e <= 1.0 - cfg.min_stress_energy_gain or (strong_service and avg_e <= premium))):
                continue
            score = cfg.service_gain_weight * metrics['weighted_service_gain'] + cfg.first_collapse_weight * metrics['weighted_first_collapse_gain'] + cfg.pareto_energy_weight * gain + cfg.energy_stress_weight * (1.0 - avg_e) - 0.09 * vl - 0.0007 * changed
            eligible.append((score, tree, mode, changed, gain, metrics, vl, vcap, er))
        if not eligible:
            self.stats['rejected'] += 1
            return (baseline, {**empty, 'alternatives': len(unique), 'pareto_candidates': len(ranked), 'reason': 'v89_service_energy_guard'})
        eligible.sort(key=lambda z: (-z[0], z[3], z[2], tuple(sorted(z[1].items()))))
        _, tree, mode, changed, gain, metrics, vl, vcap, er = eligible[0]
        for edge in list(self.pheromone):
            self.pheromone[edge] = max(0.5, self.pheromone[edge] * (1.0 - cfg.pheromone_evaporation))
        for edge in tree.items():
            self.pheromone[edge] = min(3.0, self.pheromone.get(edge, 1.0) + cfg.pheromone_reward)
        self.last_accept = round_idx
        self.stats['accepted'] += 1
        return (tree, {'accepted': True, 'changed_nodes': changed, 'alternatives': len(unique), 'pareto_candidates': len(ranked), 'reason': 'v89_service_first_accepted', 'candidate_generation_mode': mode, 'observed_context': context, 'predicted_energy_gain': round(gain, 7), 'predicted_service_gain_rounds': round(metrics['weighted_service_gain'], 7), 'predicted_worst_service_loss_rounds': round(metrics['worst_service_loss'], 7), 'predicted_stress_delivery_ratio': round(metrics['min_delivery_ratio'], 7), 'predicted_first_collapse_gain': round(metrics['weighted_first_collapse_gain'], 7), 'extra_virtual_relay_loss': round(vl, 7), 'calibrated_virtual_risk_cap': round(vcap, 7), 'horizon_predictions': metrics['horizons'], 'stress_energy_ratios': {k: round(v, 7) for k, v in er.items()}, 'worst_stress_energy_ratio': round(max(er.values()), 7)})
