"""Prospective dual-model gate against the ACTUALLY DEPLOYED V69 policy.

The ensemble is an adaptive candidate proposer, not proof of post-drift
conformal coverage. Real nontriviality means candidate tree differs from the
chosen V69 route, not merely from the raw shortest-path spanning tree.
"""
from __future__ import annotations
from v68_core import shortest_tree
from v69_policy import decide, risk_metrics

def prospective_guard(net, batteries, history, original_model, online_model, calibration, seed: int, *, updates: int, online_mae: float | None, frozen_mae: float | None, min_updates: int=2, relative_forecast_tolerance: float=0.025, baseline_tree=None):
    baseline = baseline_tree if baseline_tree is not None else shortest_tree(net, batteries)
    if updates < min_updates:
        return (baseline, {'accepted': False, 'changed_nodes': 0, 'reason': 'insufficient_matured_windows'})
    if online_mae is None or frozen_mae is None or online_mae > frozen_mae * 1.02:
        return (baseline, {'accepted': False, 'changed_nodes': 0, 'reason': 'prequential_quality_gate'})
    c = dict(calibration)
    c['normalized_upper_residual_q'] = float(c['normalized_upper_residual_q']) * 1.25
    base_frozen = risk_metrics(net, batteries, baseline, history, original_model, c)
    safe_options = []
    attempts = 0
    same_as_v69 = 0
    vetoed = 0
    for offset in (0, 911, 1889):
        candidate, proposal = decide(net, batteries, history, online_model, c, seed + offset)
        attempts += 1
        if not proposal['accepted']:
            continue
        actual_changes = sum((candidate.get(i) != baseline.get(i) for i in range(1, len(batteries))))
        if actual_changes == 0:
            same_as_v69 += 1
            continue
        candidate_frozen = risk_metrics(net, batteries, candidate, history, original_model, c)
        safe = candidate_frozen['reachable'] >= base_frozen['reachable'] and candidate_frozen['risk_count'] <= base_frozen['risk_count'] and (candidate_frozen['predicted_depletions'] <= base_frozen['predicted_depletions']) and (candidate_frozen['forecast_energy_mj'] <= base_frozen['forecast_energy_mj'] * (1 + relative_forecast_tolerance)) and (candidate_frozen['min_upper_reserve_mj'] >= base_frozen['min_upper_reserve_mj'] - 0.005)
        if safe:
            safe_options.append((candidate_frozen['forecast_energy_mj'], -candidate_frozen['min_upper_reserve_mj'], actual_changes, candidate))
        else:
            vetoed += 1
    if not safe_options:
        reason = 'all_candidates_same_as_v69' if same_as_v69 and (not vetoed) else 'dual_model_veto_or_no_proposal'
        return (baseline, {'accepted': False, 'changed_nodes': 0, 'reason': reason, 'attempted_candidates': attempts, 'same_as_v69': same_as_v69, 'vetoed': vetoed})
    _, _, changed, best = min(safe_options, key=lambda x: (x[0], x[1], x[2]))
    return (best, {'accepted': True, 'changed_nodes': changed, 'reason': 'actual_v69_reroute_dual_model_pass', 'attempted_candidates': attempts, 'same_as_v69': same_as_v69, 'vetoed': vetoed})
