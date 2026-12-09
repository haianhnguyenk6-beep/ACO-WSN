"""Pareto ACO for rooted WSN routing; no future packet observations.

Objectives (minimization): forecast energy, node battery exhaustion pressure,
and single relay *tree without reconnection* fragility proxy. The latter is
not graph two-connectivity or a measured fault-recovery probability.
"""
from __future__ import annotations
import heapq
import math
import random
from dataclasses import dataclass
from v68_core import edge_tx, RX
from v69_data import observed_rates, energy_from_rates, source_paths, HORIZON
from v69_model import forecast, upper_demand

@dataclass(frozen=True)
class SearchConfig:
    ants: int = 5
    iterations: int = 3
    evaporation: float = 0.23
    alpha: float = 0.6
    exploration: float = 0.22
    max_archive: int = 18

def valid_tree(net, tree, battery):
    active = {i for i in range(1, len(battery)) if battery[i] > 1e-12}
    if set(tree) != active:
        return False
    for node in active:
        u = node
        visited = set()
        while u:
            if u in visited or u not in tree:
                return False
            visited.add(u)
            v = tree[u]
            if v not in net.edges[u] or (v != 0 and v not in active):
                return False
            u = v
    return True

def fragility(tree, n):
    """Worst fraction disconnected among sources after one NON-SINK relay fails,
    assuming no reroute within the evaluated rooted tree.
    """
    if not tree:
        return 1.0
    eligible = set(tree)
    counts = []
    for failed in eligible:
        lost = 0
        for source in eligible:
            u = source
            seen = set()
            while u and u in tree and (u not in seen):
                seen.add(u)
                if u == failed:
                    lost += 1
                    break
                u = tree[u]
        counts.append(lost)
    return max(counts, default=len(eligible)) / max(1, len(eligible))

def metrics(net, tree, battery, history, model, cal):
    if not valid_tree(net, tree, battery):
        return {'reachable': len(source_paths(net, tree)), 'valid': False, 'energy': float('inf'), 'pressure': float('inf'), 'fragility': 1.0}
    pred = forecast(model, net, tree, history)
    upper = upper_demand(pred, cal)
    loads = energy_from_rates(net, tree, observed_rates(history, len(battery)))
    projected = sum((0.65 * float(pred[i]) + 0.35 * loads[i] * HORIZON for i in tree))
    active = list(tree)
    pressure = sum((max(0.0, upper[i] / max(0.01, battery[i]) - 0.7) ** 2 for i in active)) / max(1, len(active))
    return {'reachable': len(active), 'valid': True, 'energy': projected, 'pressure': pressure, 'fragility': fragility(tree, len(battery)), 'min_reserve': min((battery[i] - upper[i] for i in active), default=0.0), 'depletions': sum((upper[i] >= battery[i] for i in active)), 'total_frozen_forecast': sum(pred)}

def dominates(a, b, eps=1e-10):
    keys = ('energy', 'pressure', 'fragility')
    return all((a[k] <= b[k] + eps for k in keys)) and any((a[k] < b[k] - eps for k in keys))

def archive_front(items, max_items=18):
    result = []
    for tree, met in items:
        if any((dominates(other, met) for _, other in items)):
            continue
        if any((tree == t for t, _ in result)):
            continue
        result.append((tree, met))
    return sorted(result, key=lambda x: (x[1]['energy'], x[1]['fragility'], x[1]['pressure']))[:max_items]

def ant_tree(net, battery, pheromone, rng, loads, config):
    """Positive costs, root outward Dijkstra; every parent points toward sink."""
    distances = {0: 0.0}
    parents = {}
    pq = [(0.0, 0)]
    while pq:
        score, u = heapq.heappop(pq)
        if score > distances[u] + 1e-12:
            continue
        for v, d in net.edges[u].items():
            if battery[v] <= 1e-12:
                continue
            tau = max(0.1, pheromone.get((v, u), 1.0))
            forwarding = 0.0 if u == 0 else loads[u] / max(0.2, battery[u])
            mode = rng.random()
            risk_weight = 0.0 if mode < 0.28 else 0.15 if mode < 0.65 else 0.45
            jitter = 1.0 + config.exploration * (rng.random() - 0.5) * 2
            w = (edge_tx(d) + RX + risk_weight * forwarding) * jitter / tau ** config.alpha
            if w <= 0:
                raise ValueError('Nonpositive ACO weight')
            candidate = score + w
            if candidate < distances.get(v, math.inf) - 1e-12:
                distances[v] = candidate
                parents[v] = u
                heapq.heappush(pq, (candidate, v))
    return parents

def pareto_search(net, battery, baseline, history, model, cal, seed, config=None):
    cfg = config or SearchConfig()
    if cfg.ants < 1 or cfg.iterations < 1 or (not 0 < cfg.evaporation < 1) or (cfg.max_archive < 1):
        raise ValueError('Invalid Pareto ACO parameters')
    if not valid_tree(net, baseline, battery):
        return ([], {'reason': 'baseline_not_fully_connected', 'valid_candidates': 0, 'unique_alternatives': 0, 'pareto_candidates': 0})
    rng = random.Random(seed)
    phero = {(v, u): 1.0 for v in net.edges for u in net.edges[v]}
    rates = observed_rates(history, len(battery))
    loads = energy_from_rates(net, baseline, rates)
    baseline_m = metrics(net, baseline, battery, history, model, cal)
    candidates = [(baseline.copy(), baseline_m)]
    unique = {tuple(sorted(baseline.items()))}
    alternative_count = 0
    for _ in range(cfg.iterations):
        current = []
        for _ in range(cfg.ants):
            tree = ant_tree(net, battery, phero, rng, loads, cfg)
            if not valid_tree(net, tree, battery):
                continue
            key = tuple(sorted(tree.items()))
            if key in unique:
                continue
            unique.add(key)
            alternative_count += 1
            m = metrics(net, tree, battery, history, model, cal)
            current.append((tree, m))
            candidates.append((tree, m))
        for edge in phero:
            phero[edge] = max(0.1, phero[edge] * (1 - cfg.evaporation))
        elites = archive_front(current + [(baseline, baseline_m)], cfg.max_archive)
        for tree, m in elites[:5]:
            relative = m['energy'] / max(1e-06, baseline_m['energy'])
            bonus = 0.22 / max(0.25, relative)
            for v, u in tree.items():
                phero[v, u] += bonus
    front = archive_front(candidates, cfg.max_archive)
    if baseline not in [t for t, _ in front]:
        pass
    return (front, {'reason': 'searched', 'valid_candidates': len(candidates), 'unique_alternatives': alternative_count, 'pareto_candidates': len(front), 'nontrivial_on_front': sum((t != baseline for t, _ in front)), 'baseline': {k: round(v, 6) if isinstance(v, float) else v for k, v in baseline_m.items()}})
