"""Synthetic, reproducible traffic observations and future energy labels.

Only policy-visible historical packet counts are passed into forecasting;
future packet traces exist exclusively in the simulator / offline labels.
"""
from __future__ import annotations
from collections import defaultdict
import random
from v68_core import Network, edge_tx, RX
HISTORY = 10
HORIZON = 5
SCENARIOS = ('steady', 'heterogeneous', 'hotspot')

def traffic_trace(seed: int, n_nodes: int, scenario: str, rounds: int=50):
    if scenario not in SCENARIOS:
        raise ValueError('Unsupported traffic scenario')
    rng = random.Random(seed * 104729 + 6913 + SCENARIOS.index(scenario) * 711)
    rates = [0.0]
    for i in range(1, n_nodes):
        if scenario == 'steady':
            q = rng.uniform(0.59, 0.8)
        elif scenario == 'heterogeneous':
            q = rng.uniform(0.29, 0.96)
        else:
            q = rng.uniform(0.75, 0.96) if i % 5 in (1, 2) else rng.uniform(0.25, 0.58)
        rates.append(q)
    trace = [[0] + [int(rng.random() < rates[i]) for i in range(1, n_nodes)] for _ in range(rounds)]
    return trace

def observed_rates(history: list[list[int]], n_nodes: int):
    """Beta(2, 2) smoothed empirical emission rates (history only)."""
    window = history[-HISTORY:]
    k = len(window)
    return [0.0] + [(2 + sum((row[i] for row in window))) / (4 + k) for i in range(1, n_nodes)]

def energy_from_rates(net: Network, tree: dict[int, int], rates: list[float]):
    result = [0.0] * len(net.batteries)
    for i in range(1, len(net.batteries)):
        if i not in tree:
            continue
        u = i
        seen = set()
        while u != 0 and u in tree and (u not in seen):
            seen.add(u)
            v = tree[u]
            result[u] += rates[i] * edge_tx(net.edges[u][v])
            if v != 0:
                result[v] += rates[i] * RX
            u = v
    return result

def future_demand(net: Network, tree: dict[int, int], future: list[list[int]]):
    result = [0.0] * len(net.batteries)
    for row in future:
        current = energy_from_rates(net, tree, row)
        for i in range(1, len(result)):
            result[i] += current[i]
    return result

def descendants_and_depth(tree: dict[int, int], size: int):
    descendants = [0] * size
    depth = [0] * size
    for source in range(1, size):
        if source not in tree:
            continue
        u = source
        visited = set()
        hop = 0
        while u != 0 and u in tree and (u not in visited):
            visited.add(u)
            descendants[u] += 1
            u = tree[u]
            hop += 1
        depth[source] = hop
    return (descendants, depth)

def feature_rows(net: Network, tree: dict[int, int], history: list[list[int]], horizon: int=HORIZON):
    """Feature rows use only network geometry, routes, historical counts.

    The output contains one feature vector per non-sink node, including
    disconnected nodes. Battery levels are intentionally omitted from
    the energy-demand model and used by the safety gate later.
    """
    n = len(net.batteries)
    if not 1 <= horizon <= 30:
        raise ValueError('horizon outside supported range')
    observed = observed_rates(history, n)
    recent = energy_from_rates(net, tree, observed)
    fixed = energy_from_rates(net, tree, [0.0] + [0.8] * (n - 1))
    descendant, depth = descendants_and_depth(tree, n)
    result = []
    for i in range(1, n):
        result.append([horizon * recent[i], horizon * fixed[i], observed[i], descendant[i] / max(1, n - 1), depth[i] / 6.0, len(net.edges[i]) / 8.0])
    return result

def source_paths(net: Network, tree: dict[int, int]):
    """Precompute hop links; avoids an expensive walk per packet."""
    paths = {}
    for i in range(1, len(net.batteries)):
        if i not in tree:
            continue
        path = []
        seen = set()
        u = i
        while u in tree and u not in seen and (u != 0):
            seen.add(u)
            v = tree[u]
            path.append((u, v))
            u = v
        if u == 0:
            paths[i] = path
    return paths
