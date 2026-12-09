"""V74 sink-aware multiobjective routing. Heuristics, not field guarantees.

The decision sees only current battery, routes, and completed traffic history.
Candidate generation uses a bounded pheromone-guided random Dijkstra search.
No future failure, traffic, or depletion labels are inputs to choose().
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict
import heapq, math, random
from v68_core import edge_tx, RX
from v69_data import observed_rates, energy_from_rates, HISTORY
from v69_model import forecast, upper_demand
from v73_faults import check_rooted_repair

@dataclass(frozen=True)
class SinkConfig:
    retry_interval: int = 3
    ants: int = 5
    iterations: int = 3
    evaporation: float = 0.22
    load_penalties: tuple = (0.08, 0.2, 0.42, 0.7)
    max_energy_increase: float = 0.025
    max_forecast_increase: float = 0.04
    max_min_reserve_loss: float = 0.035
    max_worst_pressure_increase: float = 0.018
    min_sink_lifetime_gain: float = 0.02
    min_worst_lifetime_gain: float = 0.01
    min_energy_gain: float = 0.006

def sink_neighbors(net):
    return set(net.edges[0]) - {0}

def load_balance_metrics(net, tree, battery, history, model=None, calibration=None):
    if not check_rooted_repair(net, tree, battery):
        return {'valid': False}
    rates = observed_rates(history, len(battery))
    loads = energy_from_rates(net, tree, rates)
    active = list(tree)
    sink_relays = {i for i in tree if tree[i] == 0}
    lifetime = {i: battery[i] / max(1e-06, loads[i]) for i in active}
    sink_lifetime = min((lifetime[i] for i in sink_relays), default=0.0)
    bottleneck = min(lifetime.values(), default=0.0)
    pressure = max((loads[i] / max(0.05, battery[i]) for i in active), default=0.0)
    forecast_energy = 0.0
    reserve = 0.0
    if model is not None and calibration is not None:
        pred = forecast(model, net, tree, history)
        high = upper_demand(pred, calibration)
        forecast_energy = sum((pred[i] for i in active))
        reserve = min((battery[i] - high[i] for i in active), default=0.0)
    else:
        reserve = min((battery[i] - 5 * loads[i] for i in active), default=0.0)
        forecast_energy = sum(loads) * 5
    return {'valid': True, 'total_mj_round': sum(loads), 'sink_lifetime_proxy': sink_lifetime, 'network_lifetime_proxy': bottleneck, 'worst_pressure': pressure, 'forecast_mj_5round': forecast_energy, 'min_upper_reserve': reserve, 'sink_relays': len(sink_relays), 'reachable': len(active), 'loads': loads}

def weighted_tree(net, battery, parent_loads, pheromone, rng, penalty_scale=0.0, exploration=0.0):
    """Positive root-outward Dijkstra weights; no loops, only powered nodes."""
    distances = {0: 0.0}
    parents = {}
    pq = [(0.0, 0)]
    sink_adj = sink_neighbors(net)
    while pq:
        distance, u = heapq.heappop(pq)
        if distance > distances[u] + 1e-12:
            continue
        for v, d in net.edges[u].items():
            if battery[v] <= 1e-12:
                continue
            pressure = 0.0 if u == 0 else parent_loads[u] / max(0.15, battery[u])
            importance = 1.7 if u in sink_adj else 1.0
            jitter = 1.0 + exploration * (rng.random() * 2.0 - 1.0)
            tau = max(0.1, pheromone.get((v, u), 1.0))
            weight = (edge_tx(d) + RX + penalty_scale * importance * pressure) * jitter / tau ** 0.4
            if weight <= 0:
                raise AssertionError('Non-positive routing edge')
            new = distance + weight
            if new < distances.get(v, math.inf) - 1e-12:
                distances[v] = new
                parents[v] = u
                heapq.heappush(pq, (new, v))
    return parents

class SinkAwareACO:

    def __init__(self, seed, config=None):
        self.seed = int(seed)
        self.config = config or SinkConfig()
        self.pheromone = defaultdict(lambda: 1.0)
        self.search_calls = 0

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset()):
        cfg = self.config
        empty = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**empty, 'reason': 'invalid_baseline'})
        bm = load_balance_metrics(net, baseline, battery, history, model, calibration)
        self.search_calls += 1
        rng = random.Random(self.seed * 1000003 + round_idx * 7057 + 7400001)
        seen = {tuple(sorted(baseline.items()))}
        candidates = []
        ref_loads = bm['loads']
        for iteration in range(cfg.iterations):
            for k in range(cfg.ants):
                strength = cfg.load_penalties[(iteration * cfg.ants + k) % len(cfg.load_penalties)]
                jitter = 0.2 if k > 1 else 0.07
                tree = weighted_tree(net, battery, ref_loads, self.pheromone, rng, strength, jitter)
                key = tuple(sorted(tree.items()))
                if key in seen:
                    continue
                seen.add(key)
                m = load_balance_metrics(net, tree, battery, history, model, calibration)
                if not m['valid'] or m['reachable'] != bm['reachable']:
                    continue
                candidates.append((tree, m))
            for e in list(self.pheromone):
                self.pheromone[e] = max(0.1, self.pheromone[e] * (1 - cfg.evaporation))
            leaders = sorted(candidates, key=lambda x: (-x[1]['sink_lifetime_proxy'], x[1]['total_mj_round']))[:3]
            for tree, m in leaders:
                bonus = 0.1 * min(3.0, m['sink_lifetime_proxy'] / max(1e-06, bm['sink_lifetime_proxy']))
                for e in tree.items():
                    self.pheromone[e] += bonus
            if leaders:
                ref_loads = leaders[0][1]['loads']
        feasible = []
        for tree, m in candidates:
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if not changed:
                continue
            safe = m['total_mj_round'] <= bm['total_mj_round'] * (1 + cfg.max_energy_increase) and m['forecast_mj_5round'] <= bm['forecast_mj_5round'] * (1 + cfg.max_forecast_increase) and (m['min_upper_reserve'] >= bm['min_upper_reserve'] - cfg.max_min_reserve_loss) and (m['worst_pressure'] <= bm['worst_pressure'] + cfg.max_worst_pressure_increase)
            useful = m['sink_lifetime_proxy'] >= bm['sink_lifetime_proxy'] * (1 + cfg.min_sink_lifetime_gain) and m['network_lifetime_proxy'] >= bm['network_lifetime_proxy'] * (1 - cfg.max_worst_pressure_increase) or (m['network_lifetime_proxy'] >= bm['network_lifetime_proxy'] * (1 + cfg.min_worst_lifetime_gain) and m['sink_lifetime_proxy'] >= bm['sink_lifetime_proxy'] * 0.995) or (m['total_mj_round'] <= bm['total_mj_round'] * (1 - cfg.min_energy_gain) and m['sink_lifetime_proxy'] >= bm['sink_lifetime_proxy'] * 0.995)
            if safe and useful:
                gain = (m['sink_lifetime_proxy'] - bm['sink_lifetime_proxy']) / max(1e-08, bm['sink_lifetime_proxy'])
                lifetime = (m['network_lifetime_proxy'] - bm['network_lifetime_proxy']) / max(1e-08, bm['network_lifetime_proxy'])
                energy = (bm['total_mj_round'] - m['total_mj_round']) / max(1e-08, bm['total_mj_round'])
                feasible.append((0.6 * gain + 0.2 * lifetime + 0.2 * energy, -changed, tree, m, changed))
        if not feasible:
            return (baseline, {**empty, 'reason': 'no_guarded_sink_gain', 'alternatives': len(candidates), 'pareto_candidates': 0})
        best = max(feasible, key=lambda x: (x[0], x[1]))
        _, _, tree, m, changed = best
        return (tree, {'accepted': True, 'changed_nodes': changed, 'reason': 'guarded_sink_balance', 'alternatives': len(candidates), 'pareto_candidates': len(feasible), 'sink_lifetime_proxy_gain': round(m['sink_lifetime_proxy'] - bm['sink_lifetime_proxy'], 6), 'projected_energy_delta_round': round(m['total_mj_round'] - bm['total_mj_round'], 6)})
