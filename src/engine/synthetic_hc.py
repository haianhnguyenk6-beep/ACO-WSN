"""Exploratory local parent rewiring, independent of the sealed simulator.
All sources and duty states stay fixed; no future traffic or faults are used.
"""
from v69_data import observed_rates, energy_from_rates, source_paths
from v68_core import edge_tx, RX
from v73_faults import check_rooted_repair

def refine_tree(net, battery, tree, awake, history, max_steps=20):
    current = dict(tree)
    rates = observed_rates(history, len(battery))
    rates = [r if i in awake else 0.0 for i, r in enumerate(rates)]
    initial = energy_from_rates(net, current, rates)
    old = initial
    moves = []

    def pressure(cost):
        return max((cost[i] / battery[i] for i in current if battery[i] > 0), default=0.0)
    peak = pressure(initial)
    for _ in range(max_steps):
        paths = source_paths(net, current)
        costs = {0: 0.0}
        loads = {i: 0.0 for i in current}
        ancestors = {0: set()}
        for n, path in paths.items():
            costs[n] = sum((edge_tx(net.edges[u][v]) + (RX if v else 0.0) for u, v in path))
            ancestors[n] = {u for u, v in path}
            for u, v in path:
                loads[u] += rates[n]
        proposals = []
        for n in sorted(current):
            for p, d in sorted(net.edges[n].items()):
                if p == current[n] or p not in costs or n in ancestors[p]:
                    continue
                saving = loads[n] * (costs[n] - edge_tx(d) - (RX if p else 0.0) - costs[p])
                if saving > 1e-09:
                    proposals.append((-saving, n, p))
        best = None
        for _, n, p in sorted(proposals):
            candidate = dict(current)
            candidate[n] = p
            cost = energy_from_rates(net, candidate, rates)
            if sum(cost) >= sum(old) - 1e-09:
                continue
            if pressure(cost) > peak + 1e-10:
                continue
            if any((cost[i] > battery[i] + 1e-10 and initial[i] <= battery[i] + 1e-10 for i in current)):
                continue
            if not check_rooted_repair(net, candidate, battery):
                continue
            best = (candidate, cost, n, p)
            break
        if best is None:
            break
        candidate, cost, n, p = best
        moves.append({'node': n, 'old_parent': current[n], 'new_parent': p, 'predicted_energy_before': sum(old), 'predicted_energy_after': sum(cost)})
        current, old = (candidate, cost)
    return (current, moves)

def greedy_sources(net, battery, tree, awake, history, masks, sensing_cost, retention=0.95):
    """Coverage-preserving greedy subset of the policy's awake sources.

    Relays stay available, even if sensing is disabled. Use past observed
    rates only; preserve the complete connected coverage bitset and at least
    retention of the connected sources' forecast offered packets.
    """
    rates = observed_rates(history, len(battery))
    eligible = set(awake) & set(tree)
    fixed = set(awake) - eligible
    target = 0
    for i in eligible:
        target |= masks[i]
    selected = set()
    covered = 0
    remaining = set(eligible)
    paths = source_paths(net, tree)
    costs = {i: sensing_cost + rates[i] * sum((edge_tx(net.edges[u][v]) + (RX if v else 0.0) for u, v in paths[i])) for i in eligible}
    while covered != target:
        i = max(remaining, key=lambda j: ((masks[j] & ~covered).bit_count() / max(costs[j], 1e-12), -j))
        selected.add(i)
        remaining.remove(i)
        covered |= masks[i]
    required = retention * sum((rates[i] for i in eligible))
    while sum((rates[i] for i in selected)) + 1e-12 < required and remaining:
        i = max(remaining, key=lambda j: (rates[j] / max(costs[j], 1e-12), -j))
        selected.add(i)
        remaining.remove(i)
    return (frozenset(fixed | selected), sorted(remaining))
