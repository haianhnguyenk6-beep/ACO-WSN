"""Gated multiobjective choice, compared with the actual frozen V69 route.

A change is not a demonstrated delivery, energy, or lifetime improvement.
Only paired validation may approve deployment; this is an online heuristic.
"""
from __future__ import annotations
from dataclasses import dataclass
from v72_pareto import SearchConfig, pareto_search, metrics

@dataclass(frozen=True)
class GuardConfig:
    min_matured_updates: int = 2
    max_online_mae_ratio: float = 1.02
    max_energy_ratio: float = 1.008
    min_energy_gain: float = 0.004
    min_fragility_gain: float = 0.04
    max_pressure_increase: float = 0.012
    min_reserve_tolerance_mj: float = 0.018
    calibration_inflation: float = 1.25

def choose(net, battery, history, baseline, frozen_model, online_model, calibration, seed, updates=0, online_mae=None, frozen_mae=None, search_cfg=None, guard_cfg=None):
    cfg = guard_cfg or GuardConfig()
    if updates < cfg.min_matured_updates:
        return (baseline, {'accepted': False, 'changed_nodes': 0, 'reason': 'insufficient_matured_windows', 'unique_alternatives': 0})
    if online_mae is None or frozen_mae is None or online_mae > frozen_mae * cfg.max_online_mae_ratio:
        return (baseline, {'accepted': False, 'changed_nodes': 0, 'reason': 'prequential_mae_gate', 'unique_alternatives': 0})
    c = dict(calibration)
    c['normalized_upper_residual_q'] = float(c['normalized_upper_residual_q']) * cfg.calibration_inflation
    front, diagnostics = pareto_search(net, battery, baseline, history, online_model, c, seed, search_cfg)
    b_frozen = metrics(net, baseline, battery, history, frozen_model, c)
    b_online = metrics(net, baseline, battery, history, online_model, c)
    if not b_frozen['valid'] or not b_online['valid']:
        return (baseline, {**diagnostics, 'accepted': False, 'changed_nodes': 0, 'reason': 'baseline_invalid'})
    qualified = []
    vetoed = 0
    for tree, pred in front:
        changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
        if not changed:
            continue
        original = metrics(net, tree, battery, history, frozen_model, c)
        valid = original['valid'] and pred['valid'] and (original['reachable'] >= b_frozen['reachable']) and (original['depletions'] <= b_frozen['depletions']) and (original['min_reserve'] + cfg.min_reserve_tolerance_mj >= b_frozen['min_reserve']) and (original['pressure'] <= b_frozen['pressure'] + cfg.max_pressure_increase) and (pred['pressure'] <= b_online['pressure'] + cfg.max_pressure_increase) and (original['energy'] <= b_frozen['energy'] * cfg.max_energy_ratio) and (pred['energy'] <= b_online['energy'] * cfg.max_energy_ratio) and (pred['fragility'] <= b_online['fragility'] + 1e-12) and (original['fragility'] <= b_frozen['fragility'] + 1e-12)
        significant = pred['energy'] <= b_online['energy'] * (1 - cfg.min_energy_gain) or pred['fragility'] <= b_online['fragility'] - cfg.min_fragility_gain
        if not (valid and significant):
            vetoed += 1
            continue
        energy_reduction = (b_online['energy'] - pred['energy']) / max(1e-09, b_online['energy'])
        frag_gain = b_online['fragility'] - pred['fragility']
        score = energy_reduction + 0.12 * frag_gain
        qualified.append((score, changed, tree, pred, original))
    if not qualified:
        return (baseline, {**diagnostics, 'accepted': False, 'changed_nodes': 0, 'reason': 'no_safely_improving_pareto_route', 'vetoed': vetoed})
    score, changed, tree, pred, original = max(qualified, key=lambda x: (x[0], -x[1]))
    return (tree, {**diagnostics, 'accepted': True, 'changed_nodes': changed, 'reason': 'pareto_route_passed_dual_model_guard', 'score': round(score, 7), 'vetoed': vetoed, 'candidate_energy': round(pred['energy'], 6), 'baseline_energy': round(b_online['energy'], 6), 'candidate_fragility': round(pred['fragility'], 6), 'baseline_fragility': round(b_online['fragility'], 6)})
