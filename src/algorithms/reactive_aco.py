"""Actual Ant Colony Optimization (ACO) search for feasible rooted route trees.

Unlike V68's deterministic candidate_tree, pheromone is evaporated and
reinforced between ant iterations. Candidate scoring uses only observed traffic
history and currently available energy, never future workload realizations.
"""
from __future__ import annotations
import heapq
import random
from v68_core import edge_tx, RX
from v69_data import HORIZON, energy_from_rates, observed_rates

def random_shortest_tree(net, battery, pheromone, rng, loads, explore=0.25):
    distance = {0: 0.0}
    parents = {}
    queue = [(0.0, 0)]
    while queue:
        value, u = heapq.heappop(queue)
        if value > distance[u] + 1e-12:
            continue
        for v, d in net.edges[u].items():
            if battery[v] <= 1e-12:
                continue
            tau = max(0.2, pheromone.get((v, u), 1.0))
            relay_pressure = 0.0 if u == 0 else 0.12 * loads[u] / max(0.1, battery[u])
            jitter = 1.0 + explore * rng.random()
            w = (edge_tx(d) + RX) * jitter / tau ** 0.45 + relay_pressure
            proposed = value + w
            if proposed < distance.get(v, float('inf')) - 1e-12:
                distance[v] = proposed
                parents[v] = u
                heapq.heappush(queue, (proposed, v))
    return parents

def objective(net, tree, battery, history):
    rates = observed_rates(history, len(battery))
    demand = [x * HORIZON for x in energy_from_rates(net, tree, rates)]
    active = [i for i in range(1, len(battery)) if battery[i] > 1e-12]
    missing = len(active) - sum((i in tree for i in active))
    pressure = sum((max(0.0, demand[i] - battery[i] * 0.85) / max(0.1, battery[i]) for i in active if i in tree))
    critical = sum((demand[i] >= battery[i] * 0.9 for i in active if i in tree))
    total = sum(demand)
    return 30.0 * missing + 2.8 * critical + 1.2 * pressure + 0.3 * total

def aco_candidate(net, battery, base, history, seed, ants=4, iterations=3):
    if ants < 1 or iterations < 1:
        raise ValueError('ACO needs positive ants and iterations')
    rng = random.Random(seed)
    initial = observed_rates(history, len(battery))
    initial_load = energy_from_rates(net, base, initial)
    pheromone = {(v, u): 1.0 for v in net.edges for u in net.edges[v]}
    best = None
    best_score = float('inf')
    proposed_total = 0
    for _ in range(iterations):
        choices = []
        for _ant in range(ants):
            tree = random_shortest_tree(net, battery, pheromone, rng, initial_load)
            if not tree:
                continue
            score = objective(net, tree, battery, history)
            change = sum((base.get(i) != tree.get(i) for i in range(1, len(battery))))
            proposed_total += int(change > 0)
            choices.append((score, tree))
            if change and score < best_score:
                best_score = score
                best = tree.copy()
        for edge in pheromone:
            pheromone[edge] = max(0.2, pheromone[edge] * 0.82)
        if choices:
            score, top = min(choices, key=lambda item: item[0])
            bonus = 1.0 / (1.0 + score)
            for v, u in top.items():
                pheromone[v, u] += 5.0 * bonus
    return (best if best is not None else base.copy(), {'ants': ants, 'iterations': iterations, 'nonidentical_candidates': proposed_total, 'best_aco_objective': round(best_score, 6) if best is not None else None, 'pheromone_min': round(min(pheromone.values()), 5), 'pheromone_max': round(max(pheromone.values()), 5)})
