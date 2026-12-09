"""Identically paired workload simulator: only routing decisions can differ.

Network and all stochastic packet attempts are shared between policy runs.
No model function accepts future traffic; the simulator consumes one time-step
only after the routing decision has been made.
"""
from __future__ import annotations
from collections import defaultdict
import statistics
from v68_core import make_network, shortest_tree, edge_tx, RX
from v69_data import HISTORY, SCENARIOS, traffic_trace, source_paths
from v69_policy import decide

def simulate(seed, scenario, policy='baseline', model=None, calibration=None, rounds=32):
    if policy not in ('baseline', 'v69'):
        raise ValueError('Unknown policy')
    if scenario not in SCENARIOS:
        raise ValueError('Unknown scenario')
    if policy == 'v69' and (model is None or calibration is None):
        raise ValueError('V69 requires trained model and calibration')
    net = make_network(seed)
    battery = net.batteries.copy()
    trace = traffic_trace(seed, len(battery), scenario, rounds=HISTORY + rounds)
    packets = 0
    generated = 0
    energy = 0.0
    route_changes = 0
    accepted = 0
    first_death_round = None
    death_20pct_round = None
    decisions = []
    logs = []
    for t in range(rounds):
        history = trace[t:t + HISTORY]
        if policy == 'baseline':
            tree = shortest_tree(net, battery)
        else:
            tree, decision = decide(net, battery, history, model, calibration, seed * 1009 + t)
            decisions.append({'round': t + 1, 'accepted': decision['accepted'], 'changed_nodes': decision['changed_nodes'], 'reason': decision['reason']})
            route_changes += decision['changed_nodes']
            accepted += int(decision['accepted'])
        paths = source_paths(net, tree)
        delivered_round = 0
        row = trace[t + HISTORY]
        for source in range(1, len(battery)):
            if not row[source]:
                continue
            generated += 1
            if battery[source] <= 1e-12 or source not in paths:
                continue
            path = paths[source]
            debits = defaultdict(float)
            for u, v in path:
                debits[u] += edge_tx(net.edges[u][v])
                if v != 0:
                    debits[v] += RX
            feasible = all((battery[u] + 1e-12 >= cost for u, cost in debits.items()))
            for u, cost in debits.items():
                spent = min(battery[u], cost)
                battery[u] -= spent
                energy += spent
            if feasible:
                packets += 1
                delivered_round += 1
        alive = sum((b > 1e-12 for b in battery[1:]))
        if first_death_round is None and alive < len(battery) - 1:
            first_death_round = t + 1
        if death_20pct_round is None and alive <= 0.8 * (len(battery) - 1):
            death_20pct_round = t + 1
        logs.append({'round': t + 1, 'delivered': delivered_round, 'alive': alive, 'energy_cumulative_mj': round(energy, 4), 'generated': sum(row[1:])})
    return {'seed': seed, 'scenario': scenario, 'policy': policy, 'rounds': rounds, 'delivered': packets, 'generated': generated, 'delivery_rate': round(packets / max(1, generated), 6), 'energy_mj': round(energy, 6), 'energy_per_packet': round(energy / max(1, packets), 6), 'alive_end': sum((b > 1e-12 for b in battery[1:])), 'first_death_round': first_death_round, 'death_20pct_round': death_20pct_round, 'accepted_rounds': accepted, 'changed_routes': route_changes, 'first_decision': decisions[0] if decisions else None, 'decisions': decisions, 'log': logs}

def compare(seeds, model, calibration, rounds=32):
    rows = []
    for seed in seeds:
        scenario = SCENARIOS[seed % len(SCENARIOS)]
        base = simulate(seed, scenario, 'baseline', rounds=rounds)
        alt = simulate(seed, scenario, 'v69', model, calibration, rounds=rounds)
        rows.append({'seed': seed, 'scenario': scenario, 'base_packets': base['delivered'], 'v69_packets': alt['delivered'], 'base_energy_mj_packet': base['energy_per_packet'], 'v69_energy_mj_packet': alt['energy_per_packet'], 'base_alive': base['alive_end'], 'v69_alive': alt['alive_end'], 'base_first_death': base['first_death_round'], 'v69_first_death': alt['first_death_round'], 'base_death_20pct': base['death_20pct_round'], 'v69_death_20pct': alt['death_20pct_round'], 'changes': alt['changed_routes'], 'accepted_rounds': alt['accepted_rounds']})

    def avg(key):
        return round(statistics.mean((row[key] for row in rows)), 6)
    safe = sum((r['v69_packets'] >= r['base_packets'] and r['v69_energy_mj_packet'] <= r['base_energy_mj_packet'] for r in rows))
    return {'independent_topologies': len(rows), 'rounds': rounds, 'avg_base_packets': avg('base_packets'), 'avg_v69_packets': avg('v69_packets'), 'avg_base_mj_packet': avg('base_energy_mj_packet'), 'avg_v69_mj_packet': avg('v69_energy_mj_packet'), 'avg_base_alive': avg('base_alive'), 'avg_v69_alive': avg('v69_alive'), 'safe_pairs': safe, 'total_changes': sum((row['changes'] for row in rows)), 'accepted_rounds': sum((row['accepted_rounds'] for row in rows)), 'rows': rows}
