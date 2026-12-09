"""V68: Conditional battery-risk rollout; standalone reimplementation, not V67 source."""
from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict
import heapq, math, random, statistics

@dataclass
class Network:
    coords: list
    edges: dict
    batteries: list
    sink: int = 0

def make_network(seed: int, side: int=5) -> Network:
    rng = random.Random(seed)
    coords = [(x + rng.uniform(-0.06, 0.06), y + rng.uniform(-0.06, 0.06)) for y in range(side) for x in range(side)]
    center = side * side // 2
    coords[0], coords[center] = (coords[center], coords[0])
    edges = {i: {} for i in range(len(coords))}
    for i, (x, y) in enumerate(coords):
        for j, (xx, yy) in enumerate(coords):
            d = math.hypot(x - xx, y - yy)
            if i != j and d <= 1.54:
                edges[i][j] = d
    batteries = [float('inf')] + [rng.uniform(3.6, 6.3) for _ in range(len(coords) - 1)]
    return Network(coords, edges, batteries)

def edge_tx(d):
    return 0.055 + 0.017 * d * d
RX = 0.018

def shortest_tree(net: Network, battery: list, penalty: dict | None=None) -> dict:
    """Each node routes to sink, with a deterministic shortest-path next-hop tree."""
    penalty = penalty or {}
    dist = {0: 0.0}
    tree = {}
    pq = [(0.0, 0)]
    while pq:
        cost, u = heapq.heappop(pq)
        if cost > dist[u] + 1e-12:
            continue
        for v, d in net.edges[u].items():
            if battery[v] <= 0:
                continue
            extra = penalty.get(v, 0.0)
            proposal = cost + edge_tx(d) + RX + extra
            if proposal < dist.get(v, float('inf')) - 1e-12:
                dist[v] = proposal
                tree[v] = u
                heapq.heappush(pq, (proposal, v))
    return tree

def expected_energy(net, tree, send_rate=0.8):
    """Expected energy per round for each sensor, including forwarding traffic."""
    rate = {i: send_rate for i in range(1, len(net.coords)) if i in tree}
    energy = defaultdict(float)
    for source in range(1, len(net.coords)):
        if source not in tree:
            continue
        p = source
        visited = set()
        while p != 0 and p in tree and (p not in visited):
            visited.add(p)
            q = tree[p]
            d = net.edges[p][q]
            energy[p] += send_rate * edge_tx(d)
            if q != 0:
                energy[q] += send_rate * RX
            p = q
    return [0.0] + [energy[i] for i in range(1, len(net.coords))]

def predict(net, battery, tree, horizon=5, send_rate=0.8, stress=1.15):
    costs = expected_energy(net, tree, send_rate)
    risk = []
    remaining = []
    for i in range(1, len(battery)):
        if i not in tree:
            risk.append(1.0)
            remaining.append(0.0)
            continue
        demand = costs[i] * horizon * stress
        rem = battery[i] - demand
        remaining.append(rem)
        risk.append(min(1.0, max(0.0, (demand - battery[i] + 0.5) / 1.0)))
    return {'max_risk_proxy': round(max(risk, default=0), 5), 'nodes_at_risk': sum((r >= 0.5 for r in risk)), 'min_predicted_battery': round(min(remaining, default=0), 5), 'mean_energy_round': round(sum(costs), 5), 'costs': costs}

def candidate_tree(net, battery, base, alpha=0.12):
    base_cost = expected_energy(net, base)
    penalty = {i: alpha * base_cost[i] / max(0.35, battery[i]) for i in range(1, len(battery)) if battery[i] > 0}
    return shortest_tree(net, battery, penalty)

def decide(net, battery, horizon=5, alpha=0.12, improvement=0.015, risk_tolerance=0):
    base = shortest_tree(net, battery)
    alt = candidate_tree(net, battery, base, alpha)
    b = predict(net, battery, base, horizon)
    a = predict(net, battery, alt, horizon)
    changed = sum((base.get(i) != alt.get(i) for i in range(1, len(battery))))
    acceptable = changed > 0 and a['nodes_at_risk'] <= b['nodes_at_risk'] + risk_tolerance and (a['min_predicted_battery'] >= b['min_predicted_battery'] + improvement) and (a['mean_energy_round'] <= b['mean_energy_round'] * 1.04)
    return (alt if acceptable else base, {'accepted': acceptable, 'changed_nodes': changed if acceptable else 0, 'proposed_changes': changed, 'baseline': {k: v for k, v in b.items() if k != 'costs'}, 'candidate': {k: v for k, v in a.items() if k != 'costs'}})

def simulate(seed, policy='baseline', rounds=32, alpha=0.12, improvement=0.015, horizon=5):
    net = make_network(seed)
    rng = random.Random(seed + 100000)
    battery = net.batteries.copy()
    delivered = 0
    generated = 0
    consumed = 0.0
    changes = 0
    accepted = 0
    log = []
    first_decision = None
    for t in range(rounds):
        if policy == 'prospective':
            tree, decision = decide(net, battery, horizon, alpha, improvement)
            if first_decision is None:
                first_decision = decision
            changes += decision['changed_nodes']
            accepted += int(decision['accepted'])
        else:
            tree = shortest_tree(net, battery)
        round_delivered = 0
        for source in range(1, len(battery)):
            if battery[source] <= 0 or rng.random() > 0.8:
                continue
            generated += 1
            route = []
            cur = source
            seen = set()
            while cur != 0 and cur in tree and (cur not in seen) and (battery[cur] > 0):
                seen.add(cur)
                nxt = tree[cur]
                route.append((cur, nxt))
                cur = nxt
            if cur != 0:
                continue
            debits = defaultdict(float)
            for u, v in route:
                debits[u] += edge_tx(net.edges[u][v])
                if v != 0:
                    debits[v] += RX
            if any((battery[u] < cost for u, cost in debits.items())):
                for u, cost in debits.items():
                    spent = min(battery[u], cost)
                    battery[u] -= spent
                    consumed += spent
                continue
            for u, cost in debits.items():
                battery[u] -= cost
                consumed += cost
            delivered += 1
            round_delivered += 1
        log.append({'round': t + 1, 'packets': round_delivered, 'alive': sum((b > 0 for b in battery[1:])), 'energy_mj': round(consumed, 4)})
    return {'seed': seed, 'policy': policy, 'delivered': delivered, 'generated': generated, 'delivery_rate': round(delivered / max(1, generated), 5), 'energy_mj': round(consumed, 5), 'energy_per_packet': round(consumed / max(1, delivered), 6), 'alive_end': sum((b > 0 for b in battery[1:])), 'accepted_rounds': accepted, 'changed_routes': changes, 'log': log, 'first_decision': first_decision}

def compare(seeds, alpha=0.12, improvement=0.015):
    rows = []
    for seed in seeds:
        b = simulate(seed, 'baseline')
        a = simulate(seed, 'prospective', alpha=alpha, improvement=improvement)
        rows.append({'seed': seed, 'base_packets': b['delivered'], 'v68_packets': a['delivered'], 'base_mj_packet': b['energy_per_packet'], 'v68_mj_packet': a['energy_per_packet'], 'base_alive': b['alive_end'], 'v68_alive': a['alive_end'], 'route_changes': a['changed_routes'], 'accepted_rounds': a['accepted_rounds']})

    def avg(k):
        return round(statistics.mean((r[k] for r in rows)), 6)
    return {'n_independent_topologies': len(rows), 'alpha': alpha, 'improvement': improvement, 'avg_base_packets': avg('base_packets'), 'avg_v68_packets': avg('v68_packets'), 'avg_base_mj_packet': avg('base_mj_packet'), 'avg_v68_mj_packet': avg('v68_mj_packet'), 'total_route_changes': sum((r['route_changes'] for r in rows)), 'safe_pair_count': sum((r['v68_packets'] >= r['base_packets'] and r['v68_mj_packet'] <= r['base_mj_packet'] for r in rows)), 'rows': rows}
