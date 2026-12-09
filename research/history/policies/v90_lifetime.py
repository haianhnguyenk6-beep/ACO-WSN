"""V90: causal multi-objective relay-energy balancing and service-first ACO.

Research simulator only. The forecasts are heuristic past-traffic extrapolations,
not a guarantee of wireless availability, QoS, or lifetime on hardware.
"""
from __future__ import annotations
from dataclasses import dataclass
from v89_service_first import ServiceFirstConfig, service_first_local_candidates
from v85_generator import context_candidates
from v86_service_gain import recovery_candidates
from v88_energy_service import multihorizon_forecast, forecast_delta, stress_energy_ratios
from v84_conditional import validate_conditional_calibration, context_of
from v73_faults import check_rooted_repair
from v78_recovery import choose_virtual_relays, virtual_relay_fractions, failure_guard
from v74_balancer import load_balance_metrics, sink_neighbors
from v69_data import observed_rates, energy_from_rates

@dataclass(frozen=True)
class LifetimeBalanceConfig(ServiceFirstConfig):
    """All hyperparameters frozen on development seeds, not validation/holdout."""
    max_evaluated: int = 13
    max_changed_parents: int = 10
    min_energy_saving: float = 0.0003
    min_weighted_service_gain: float = 0.045
    max_mean_service_loss: float = 0.36
    max_extra_virtual_loss: float = 0.026
    min_horizon_delivery_ratio: float = 0.998
    max_observed_energy_ratio: float = 1.0008
    max_stress_energy_ratio: float = 1.005
    min_stress_energy_gain: float = 0.0003
    service_premium_required: float = 0.14
    max_service_premium_energy_ratio: float = 1.001
    pareto_service_weight: float = 0.105
    near_sink_pressure_weight: float = 0.01
    near_sink_critical_weight: float = 0.008
    energy_saving_weight: float = 2.8
    risk_weight: float = 0.16
    service_debt_boost: float = 1.7
    max_service_debt: float = 0.32
    min_gap_rounds: int = 2

def relay_pressure(net, tree, battery, history):
    """Compute load/battery pressure from the *observed* packet rates only."""
    rates = observed_rates(history, len(battery))
    loads = energy_from_rates(net, tree, rates)
    sinks = [i for i in sink_neighbors(net) if 0 < i < len(battery) and battery[i] > 1e-12]
    if not sinks:
        return {'mean': 0.0, 'maximum': 0.0, 'load_cv': 0.0}
    pressures = [loads[i] / max(0.1, battery[i]) for i in sinks]
    mean = sum(pressures) / len(pressures)
    return {'mean': mean, 'maximum': max(pressures), 'load_cv': (sum(((x - mean) ** 2 for x in pressures)) / len(pressures)) ** 0.5 / max(1e-09, mean)}

class AdaptiveLifetimeACO:
    """Service-first candidate ranking with bounded energy and relay pressure.

    Only state-changing route acceptances update pheromone and last_accept.
    Calibration is an empirical shrinkage factor, not conditional coverage.
    """

    def __init__(self, seed, config=None, v84_risk=None, v85_risk=None, v86_risk=None, v87_risk=None, v88_risk=None, v89_risk=None, v90_risk=None):
        validate_conditional_calibration(v84_risk)
        for name, r in [('V85', v85_risk), ('V86', v86_risk), ('V87', v87_risk), ('V88', v88_risk), ('V89', v89_risk)]:
            if not isinstance(r, dict) or r.get('version') != name or (not 0.5 <= r.get('risk_scale', 0) <= 1.0):
                raise ValueError('Missing or invalid ' + name + ' frozen calibration')
        if v90_risk is not None and (v90_risk.get('version') != 'V90' or not 0.5 <= v90_risk.get('risk_scale', 0) <= 1.0):
            raise ValueError('Invalid V90 calibration')
        self.seed = int(seed)
        self.config = config or LifetimeBalanceConfig()
        cfg = self.config
        if len(cfg.horizons) != len(cfg.horizon_weights) or cfg.max_evaluated < 1 or any((h < 1 for h in cfg.horizons)):
            raise ValueError('Invalid multi-horizon config')
        self.v84_risk = v84_risk
        self.scale = min(v85_risk['risk_scale'], v86_risk['risk_scale']) * v87_risk['risk_scale'] * v88_risk['risk_scale'] * v89_risk['risk_scale'] * (1.0 if v90_risk is None else v90_risk['risk_scale'])
        self.pheromone = {}
        self.last_accept = -100000
        self.stats = {'proposed': 0, 'evaluated': 0, 'accepted': 0, 'rejected': 0}

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        empty = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'v90_no_candidate'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**empty, 'reason': 'invalid_baseline'})
        if round_idx - self.last_accept < cfg.min_gap_rounds:
            return (baseline, {**empty, 'reason': 'v90_cooldown'})
        context, cv, distress = context_of(history, service_history, cfg.context_cv_cutoff)
        caps = self.v84_risk['contexts'][context]
        debt = sum((float(x) < 0.75 for x in service_history[-6:])) / max(1, len(service_history[-6:]))
        proposals = context_candidates(net, battery, baseline, history, service_history, self.seed, round_idx, self.pheromone, cfg)
        proposals += recovery_candidates(net, battery, baseline, history, self.seed, round_idx, self.pheromone, cfg)
        proposals += service_first_local_candidates(net, battery, baseline, history, self.seed, round_idx, cfg)
        uniq = {}
        for tree, mode in proposals:
            if tree != baseline and check_rooted_repair(net, tree, battery):
                uniq.setdefault(tuple(sorted(tree.items())), (tree, mode))
        self.stats['proposed'] += len(uniq)
        if not uniq:
            return (baseline, {**empty, 'reason': 'v90_no_rooted_candidate'})
        base_energy = load_balance_metrics(net, baseline, battery, history, model, calibration)['total_mj_round']
        base_pressure = relay_pressure(net, baseline, battery, history)
        prescreen = []
        for tree, mode in uniq.values():
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if not 0 < changed <= cfg.max_changed_parents:
                continue
            cost = load_balance_metrics(net, tree, battery, history, model, calibration)['total_mj_round']
            energy_gain = 1.0 - cost / max(1e-12, base_energy)
            if energy_gain < -cfg.max_energy_increase:
                continue
            pressure = relay_pressure(net, tree, battery, history)
            pressure_gain = (base_pressure['maximum'] - pressure['maximum']) / max(1e-09, base_pressure['maximum'])
            score = cfg.energy_saving_weight * energy_gain + cfg.near_sink_pressure_weight * pressure_gain - 0.0004 * changed
            prescreen.append((score, energy_gain, pressure_gain, changed, tree, mode))
        prescreen.sort(key=lambda x: (-x[0], x[3], x[5], tuple(sorted(x[4].items()))))
        prescreen = prescreen[:cfg.max_evaluated]
        if not prescreen:
            return (baseline, {**empty, 'alternatives': len(uniq), 'reason': 'v90_prescreen'})
        before = multihorizon_forecast(net, baseline, battery, history, cfg.horizons)
        eligible = []
        for _, gain, pressure_gain, changed, tree, mode in prescreen:
            self.stats['evaluated'] += 1
            after = multihorizon_forecast(net, tree, battery, history, cfg.horizons)
            pred = forecast_delta(before, after, cfg.horizons, cfg.horizon_weights)
            relays = choose_virtual_relays(net, battery, baseline, tree, cfg.virtual_relays)
            b = virtual_relay_fractions(net, baseline, battery, history, relays)
            a = virtual_relay_fractions(net, tree, battery, history, relays)
            _, virtual_loss = failure_guard(b, a, float('inf'))
            vl = max(0.0, virtual_loss)
            cap = min(cfg.max_extra_virtual_loss, caps['virtual_loss_cap'] * self.scale)
            if distress:
                cap *= 0.7
            if not (vl <= cap + 1e-12 and pred['worst_service_loss'] <= cfg.max_mean_service_loss * self.scale + 1e-12 and (pred['min_delivery_ratio'] >= cfg.min_horizon_delivery_ratio - 1e-12) and (gain >= cfg.min_energy_saving or pred['weighted_service_gain'] >= cfg.min_weighted_service_gain) and (not distress or pred['weighted_service_gain'] >= 0)):
                continue
            er = stress_energy_ratios(net, baseline, tree, history)
            worst = max(er.values())
            avg = sum(er.values()) / len(er)
            strong = pred['weighted_service_gain'] >= cfg.service_premium_required and pred['weighted_first_collapse_gain'] >= 0
            premium = cfg.max_service_premium_energy_ratio * self.scale + (1.0 - self.scale)
            if not (er['observed'] <= cfg.max_observed_energy_ratio + 1e-12 and worst <= cfg.max_stress_energy_ratio + 1e-12 and (avg <= 1.0 - cfg.min_stress_energy_gain or (strong and avg <= premium))):
                continue
            score = cfg.pareto_service_weight * (1.0 + cfg.service_debt_boost * min(debt, cfg.max_service_debt)) * pred['weighted_service_gain'] + cfg.first_collapse_weight * pred['weighted_first_collapse_gain'] + cfg.energy_saving_weight * gain + cfg.near_sink_pressure_weight * pressure_gain + cfg.energy_stress_weight * (1.0 - avg) - cfg.risk_weight * vl - 0.0006 * changed
            eligible.append((score, tree, mode, changed, gain, pred, vl, cap, er, pressure_gain))
        if not eligible:
            self.stats['rejected'] += 1
            return (baseline, {**empty, 'alternatives': len(uniq), 'pareto_candidates': len(prescreen), 'reason': 'v90_service_energy_guard'})
        eligible.sort(key=lambda x: (-x[0], x[3], x[2], tuple(sorted(x[1].items()))))
        _, tree, mode, changed, gain, pred, vl, cap, er, pressure_gain = eligible[0]
        for edge in list(self.pheromone):
            self.pheromone[edge] = max(0.5, self.pheromone[edge] * (1.0 - cfg.pheromone_evaporation))
        for edge in tree.items():
            self.pheromone[edge] = min(3.0, self.pheromone.get(edge, 1.0) + cfg.pheromone_reward)
        self.last_accept = round_idx
        self.stats['accepted'] += 1
        return (tree, {'accepted': True, 'changed_nodes': changed, 'alternatives': len(uniq), 'pareto_candidates': len(prescreen), 'reason': 'v90_lifetime_accepted', 'candidate_generation_mode': mode, 'observed_context': context, 'predicted_energy_gain': round(gain, 7), 'predicted_service_gain_rounds': round(pred['weighted_service_gain'], 7), 'predicted_worst_service_loss_rounds': round(pred['worst_service_loss'], 7), 'predicted_stress_delivery_ratio': round(pred['min_delivery_ratio'], 7), 'predicted_first_collapse_gain': round(pred['weighted_first_collapse_gain'], 7), 'extra_virtual_relay_loss': round(vl, 7), 'calibrated_virtual_risk_cap': round(cap, 7), 'horizon_predictions': pred['horizons'], 'stress_energy_ratios': {k: round(v, 7) for k, v in er.items()}, 'worst_stress_energy_ratio': round(max(er.values()), 7), 'predicted_near_sink_peak_pressure_gain': round(pressure_gain, 7), 'recent_service_debt': round(debt, 7)})
