"""Independent physical relay-failure process for V73.

The simulator owns the *entire* schedule. The routing policy receives ONLY
observed failed nodes at the beginning of the current round. Failure itself
removes a sensor, not a wire; the physical graph of remaining nodes is fixed.
"""
from __future__ import annotations
from collections import deque
import random
from v68_core import shortest_tree
FAULT_MODES = ('none', 'single_relay', 'two_at_once', 'staggered_relays')

def physical_reachable(net, battery):
    """Current sink-connected component of powered and nonfailed nodes."""
    visited = {0}
    queue = deque([0])
    while queue:
        u = queue.popleft()
        for v in net.edges[u]:
            if v not in visited and battery[v] > 1e-12:
                visited.add(v)
                queue.append(v)
    return visited

def affected_sources(tree, failed):
    """Sources whose pre-failure tree path included a failed sensor."""
    affected = []
    for i in tree:
        path = set()
        u = i
        while u and u in tree and (u not in path):
            path.add(u)
            u = tree[u]
        if path & set(failed):
            affected.append(i)
    return affected

def fault_schedule(net, seed, mode, rounds=44):
    if mode not in FAULT_MODES:
        raise ValueError('Invalid fault mode')
    if rounds < 12:
        raise ValueError('Need at least 12 rounds')
    if mode == 'none':
        return {}
    tree = shortest_tree(net, net.batteries)
    rng = random.Random(7300059 + seed * 7919 + FAULT_MODES.index(mode) * 1021)
    influence = {i: len(affected_sources(tree, {i})) for i in tree}
    pool = sorted(tree, key=lambda i: (-influence[i], i))
    top = pool[:max(3, min(8, len(pool)))]
    first = top[rng.randrange(len(top))]
    others = [i for i in pool if i != first]
    second = others[rng.randrange(min(10, len(others)))]
    first_round = min(rounds - 4, max(6, rounds // 3))
    later_round = min(rounds - 2, max(first_round + 2, 2 * rounds // 3))
    if mode == 'single_relay':
        return {first_round: (first,)}
    if mode == 'two_at_once':
        return {first_round: (first, second)}
    return {first_round: (first,), later_round: (second,)}

def check_rooted_repair(net, tree, battery):
    """True iff tree covers exactly the reachable active component.

    A node that is physically isolated must NOT be counted as recovered.
    """
    wanted = physical_reachable(net, battery) - {0}
    if set(tree) != wanted:
        return False
    for source in tree:
        seen = set()
        u = source
        while u != 0:
            if u in seen or u not in tree:
                return False
            seen.add(u)
            v = tree[u]
            if v not in net.edges[u] or battery[u] <= 1e-12 or (v != 0 and battery[v] <= 1e-12):
                return False
            u = v
    return True
