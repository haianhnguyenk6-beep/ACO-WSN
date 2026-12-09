"""Prospective learned + calibrated selection with explicit fallback."""
from __future__ import annotations
from v68_core import shortest_tree
from v69_aco import aco_candidate
from v69_data import energy_from_rates, observed_rates
from v69_model import forecast, upper_demand

def risk_metrics(net, battery, tree, history, model, calibration):
    pred = forecast(model, net, tree, history)
    high = upper_demand(pred, calibration)
    active = [i for i in range(1, len(battery)) if battery[i] > 1e-12]
    reachable = [i for i in active if i in tree]
    min_reserve = min((battery[i] - high[i] for i in reachable), default=-float('inf'))
    risky = sum((high[i] > 0.9 * battery[i] for i in reachable))
    dead = sum((high[i] >= battery[i] for i in reachable))
    return {'forecast_energy_mj': sum(pred), 'risk_count': risky, 'predicted_depletions': dead, 'min_upper_reserve_mj': min_reserve, 'reachable': len(reachable), 'max_upper_demand_mj': max(high, default=0)}

def decide(net, battery, history, model, calibration, seed, energy_allowance=0.04, min_reserve_gain=0.012):
    baseline = shortest_tree(net, battery)
    alternative, aco_info = aco_candidate(net, battery, baseline, history, seed=seed)
    b = risk_metrics(net, battery, baseline, history, model, calibration)
    a = risk_metrics(net, battery, alternative, history, model, calibration)
    changed = sum((baseline.get(i) != alternative.get(i) for i in range(1, len(battery))))
    acceptable = changed > 0 and a['reachable'] >= b['reachable'] and (a['risk_count'] <= b['risk_count']) and (a['predicted_depletions'] <= b['predicted_depletions']) and (a['forecast_energy_mj'] <= b['forecast_energy_mj'] * (1 + energy_allowance)) and (a['min_upper_reserve_mj'] >= b['min_upper_reserve_mj'] + min_reserve_gain)
    return (alternative if acceptable else baseline, {'accepted': bool(acceptable), 'changed_nodes': changed if acceptable else 0, 'proposed_changes': changed, 'baseline': {k: round(v, 5) if isinstance(v, float) else v for k, v in b.items()}, 'candidate': {k: round(v, 5) if isinstance(v, float) else v for k, v in a.items()}, 'aco': aco_info, 'reason': 'safety_and_gain' if acceptable else 'fallback_to_baseline'})
