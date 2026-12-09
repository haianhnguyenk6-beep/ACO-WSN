"""Fault-aware Pareto ACO repair with a conservative V69 comparison.

No future node failures, packet attempts or battery observations are passed to
choose(). This is a heuristic and cannot guarantee lifetime improvement.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict
import math, random
from v68_core import edge_tx, RX
from v69_data import HISTORY, HORIZON, observed_rates, energy_from_rates
from v69_model import forecast, upper_demand
from v72_pareto import SearchConfig, ant_tree, archive_front, fragility
from v73_faults import check_rooted_repair, physical_reachable

@dataclass(frozen=True)
class RepairConfig:
    min_relative_energy_gain: float = 0.0015
    min_absolute_pressure_gain: float = 0.012
    min_absolute_fragility_gain: float = 0.025
    max_energy_increase: float = 0.002
    max_pressure_increase: float = 0.008
    max_fragility_increase: float = 1e-06
    max_min_reserve_loss_mj: float = 0.035
    retry_interval: int = 4
    ants: int = 5
    iterations: int = 3
    evaporation: float = 0.23

def repair_metrics(net, tree, battery, history, model, cal):
    if not check_rooted_repair(net, tree, battery):
        return {'valid': False, 'energy': math.inf, 'pressure': math.inf, 'fragility': math.inf, 'min_reserve': -math.inf, 'reachable': len(tree)}
    rates = observed_rates(history, len(battery))
    physical = energy_from_rates(net, tree, rates)
    pred = forecast(model, net, tree, history)
    upper = upper_demand(pred, cal)
    nodes = list(tree)
    project = sum((0.5 * HORIZON * physical[i] + 0.5 * pred[i] for i in nodes))
    pressure = max((upper[i] / max(0.1, battery[i]) for i in nodes), default=0.0)
    reserve = min((battery[i] - upper[i] for i in nodes), default=0.0)
    return {'valid': True, 'energy': project, 'pressure': pressure, 'fragility': fragility(tree, len(battery)), 'min_reserve': reserve, 'reachable': len(nodes)}

class FaultRepairACO:

    def __init__(self, seed, config=None):
        self.seed = int(seed)
        self.config = config or RepairConfig()
        self.pheromone = defaultdict(lambda: 1.0)
        self.search_calls = 0

    def choose(self, net, battery, history, baseline, frozen_model, calibration, round_idx, observed_faults):
        """Return selected route and auditable decision vs actual V69 parents."""
        cfg = self.config
        zero = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0}
        if not observed_faults:
            return (baseline, {**zero, 'reason': 'no_observed_relay_fault'})
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**zero, 'reason': 'baseline_not_rooted'})
        base = repair_metrics(net, baseline, battery, history, frozen_model, calibration)
        if not base['valid']:
            return (baseline, {**zero, 'reason': 'invalid_baseline'})
        self.search_calls += 1
        rng = random.Random(self.seed * 1000003 + round_idx * 7879)
        loads = energy_from_rates(net, baseline, observed_rates(history, len(battery)))
        config = SearchConfig(ants=cfg.ants, iterations=cfg.iterations, evaporation=cfg.evaporation)
        collected = [(baseline.copy(), base)]
        unique = {tuple(sorted(baseline.items()))}
        alternatives = 0
        for _ in range(cfg.iterations):
            proposals = []
            for _ in range(cfg.ants):
                t = ant_tree(net, battery, self.pheromone, rng, loads, config)
                key = tuple(sorted(t.items()))
                if key in unique:
                    continue
                unique.add(key)
                m = repair_metrics(net, t, battery, history, frozen_model, calibration)
                if m['valid']:
                    alternatives += 1
                    proposals.append((t, m))
                    collected.append((t, m))
            for e in list(self.pheromone):
                self.pheromone[e] = max(0.1, self.pheromone[e] * (1 - cfg.evaporation))
            elites = archive_front(proposals + [(baseline, base)], max_items=12)
            for tree, met in elites[:4]:
                benefit = 0.17 / max(0.25, met['energy'] / max(base['energy'], 1e-09))
                for edge in tree.items():
                    self.pheromone[edge] += benefit
        pareto = archive_front(collected, max_items=18)
        qualified = []
        for tree, m in pareto:
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if not changed:
                continue
            conservative = m['reachable'] >= base['reachable'] and m['energy'] <= base['energy'] * (1 + cfg.max_energy_increase) and (m['pressure'] <= base['pressure'] + cfg.max_pressure_increase) and (m['fragility'] <= base['fragility'] + cfg.max_fragility_increase) and (m['min_reserve'] + cfg.max_min_reserve_loss_mj >= base['min_reserve'])
            material = m['energy'] <= base['energy'] * (1 - cfg.min_relative_energy_gain) or m['pressure'] <= base['pressure'] - cfg.min_absolute_pressure_gain or m['fragility'] <= base['fragility'] - cfg.min_absolute_fragility_gain
            if conservative and material:
                score = (base['energy'] - m['energy']) / max(1e-09, base['energy']) + 0.08 * (base['pressure'] - m['pressure']) + 0.15 * (base['fragility'] - m['fragility'])
                qualified.append((score, -changed, tree, m, changed))
        if not qualified:
            return (baseline, {**zero, 'reason': 'no_guarded_pareto_improvement', 'alternatives': alternatives, 'pareto_candidates': len(pareto)})
        score, _, best, met, changed = max(qualified, key=lambda x: (x[0], x[1]))
        return (best, {'accepted': True, 'changed_nodes': changed, 'alternatives': alternatives, 'pareto_candidates': len(pareto), 'reason': 'accepted_repair_candidate', 'projected_energy_delta_mj': round(met['energy'] - base['energy'], 7), 'estimated_fragility_delta': round(met['fragility'] - base['fragility'], 6), 'score': round(score, 7)})
