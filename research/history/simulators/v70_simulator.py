"""Paired, chronological V69-frozen versus V70-drift-adaptive simulator.

Neither policy, monitor, nor learner receives the unobserved trace suffix.
Drift occurs only in the environment. A fixed per-topology traffic attempt
sequence is shared across both policies (not identical delivered packets).
"""
from __future__ import annotations
from collections import defaultdict
import statistics
from v68_core import make_network, shortest_tree, edge_tx, RX
from v69_data import HISTORY, HORIZON, source_paths
from v69_policy import decide
from v70_stream import STREAM_SCENARIOS, make_trace, DriftMonitor
from v70_online import OnlineRidge, register_pending, mature_pending
ROUNDS = 44
SHIFT = 21

def simulate(seed: int, scenario: str, policy: str, model: dict, calibration: dict, rounds: int=ROUNDS, shift_round: int=SHIFT):
    if policy not in ('v69_fixed', 'v70_adaptive'):
        raise ValueError('Bad policy')
    if scenario not in STREAM_SCENARIOS:
        raise ValueError('Bad scenario')
    if rounds < 12 or not 0 < shift_round < rounds:
        raise ValueError('Bad rounds or shift')
    net = make_network(seed)
    batteries = net.batteries.copy()
    trace = make_trace(seed, len(batteries), scenario, rounds, shift_round)
    completed = []
    monitor = DriftMonitor(trace[:HISTORY].copy())
    learner = OnlineRidge(model)
    pending = []
    delivered = generated = accepted = changes = 0
    total_energy = 0.0
    first_death = None
    logs = []
    decisions = []
    alert_round = None
    pre = {'delivered': 0, 'generated': 0, 'energy_mj': 0.0}
    post = {'delivered': 0, 'generated': 0, 'energy_mj': 0.0}
    for t in range(rounds):
        matured = []
        if policy == 'v70_adaptive':
            pending, matured = mature_pending(learner, net, pending, completed)
            if monitor.inspect(completed, t):
                alert_round = t
        historical = (trace[:HISTORY] + completed)[-HISTORY:]
        cooldown = policy == 'v70_adaptive' and alert_round is not None and (t < alert_round + HORIZON or learner.updates == 0)
        if cooldown:
            tree = shortest_tree(net, batteries)
            info = {'accepted': False, 'changed_nodes': 0, 'reason': 'drift_cooldown'}
        else:
            working_model = learner.checkpoint() if policy == 'v70_adaptive' and alert_round is not None else model
            c = calibration
            if policy == 'v70_adaptive' and alert_round is not None:
                c = dict(calibration)
                c['normalized_upper_residual_q'] = round(float(calibration['normalized_upper_residual_q']) * 1.25, 10)
            tree, info = decide(net, batteries, historical, working_model, c, seed * 1009 + t)
        changed = int(info['changed_nodes'])
        changes += changed
        accepted += int(info['accepted'])
        if policy == 'v70_adaptive' and alert_round is not None:
            pending.append(register_pending(net, tree, historical, t, model, learner))
        row = trace[HISTORY + t]
        sub = pre if t < shift_round else post
        round_energy = 0.0
        packet_count = 0
        paths = source_paths(net, tree)
        for source in range(1, len(batteries)):
            if row[source] == 0:
                continue
            generated += 1
            sub['generated'] += 1
            if batteries[source] <= 1e-12 or source not in paths:
                continue
            debit = defaultdict(float)
            for u, v in paths[source]:
                debit[u] += edge_tx(net.edges[u][v])
                if v != 0:
                    debit[v] += RX
            feasible = all((batteries[u] + 1e-12 >= cost for u, cost in debit.items()))
            for u, cost in debit.items():
                spent = min(batteries[u], cost)
                batteries[u] -= spent
                round_energy += spent
            if feasible:
                delivered += 1
                sub['delivered'] += 1
                packet_count += 1
        completed.append(row)
        total_energy += round_energy
        sub['energy_mj'] += round_energy
        alive = sum((b > 1e-12 for b in batteries[1:]))
        if first_death is None and alive < len(batteries) - 1:
            first_death = t + 1
        logs.append({'round': t + 1, 'period': 'pre' if t < shift_round else 'post', 'generated': sum(row[1:]), 'delivered': packet_count, 'energy_mj': round(round_energy, 6), 'alive': alive, 'drift_score': round(monitor.last_score, 5) if policy == 'v70_adaptive' else None, 'drift_alert': bool(alert_round == t), 'updates': learner.updates, 'matured_this_round': len(matured), 'decision': info['reason'], 'changed_nodes': changed})
        decisions.append({'round': t + 1, 'accepted': bool(info['accepted']), 'changed_nodes': changed, 'reason': info['reason']})
    for stats in (pre, post):
        stats['energy_mj'] = round(stats['energy_mj'], 6)
        stats['mj_per_packet'] = round(stats['energy_mj'] / max(1, stats['delivered']), 6)
    return {'seed': seed, 'scenario': scenario, 'policy': policy, 'rounds': rounds, 'true_shift_round': shift_round + 1 if scenario != 'stationary' else None, 'detected_round': alert_round + 1 if alert_round is not None else None, 'detected_delay': alert_round - shift_round if alert_round is not None and scenario != 'stationary' else None, 'drift_max_score': round(monitor.max_score, 5), 'delivered': delivered, 'generated': generated, 'energy_mj': round(total_energy, 6), 'energy_per_packet': round(total_energy / max(1, delivered), 6), 'alive_end': sum((b > 1e-12 for b in batteries[1:])), 'first_death_round': first_death, 'accepted_rounds': accepted, 'changed_routes': changes, 'online_updates': learner.updates, 'online_examples': learner.examples, 'prequential_v69_mae_mj': round(statistics.mean(learner.prequential_v69_errors), 6) if learner.prequential_v69_errors else None, 'prequential_v70_mae_mj': round(statistics.mean(learner.prequential_online_errors), 6) if learner.prequential_online_errors else None, 'matured_starts': learner.matured_starts, 'post': post, 'pre': pre, 'log': logs, 'decisions': decisions}

def compare(seeds: list[int], model: dict, calibration: dict, rounds: int=ROUNDS, shift_round: int=SHIFT):
    rows = []
    for idx, seed in enumerate(seeds):
        scenario = STREAM_SCENARIOS[idx % len(STREAM_SCENARIOS)]
        base = simulate(seed, scenario, 'v69_fixed', model, calibration, rounds, shift_round)
        alt = simulate(seed, scenario, 'v70_adaptive', model, calibration, rounds, shift_round)
        assert base['generated'] == alt['generated'] and base['pre']['generated'] == alt['pre']['generated']
        rows.append({'seed': seed, 'scenario': scenario, 'true_shift_round': alt['true_shift_round'], 'alert_round': alt['detected_round'], 'detection_delay': alt['detected_delay'], 'v69_packets': base['delivered'], 'v70_packets': alt['delivered'], 'v69_mj_packet': base['energy_per_packet'], 'v70_mj_packet': alt['energy_per_packet'], 'v69_alive': base['alive_end'], 'v70_alive': alt['alive_end'], 'v69_post_packets': base['post']['delivered'], 'v70_post_packets': alt['post']['delivered'], 'v69_post_mj_packet': base['post']['mj_per_packet'], 'v70_post_mj_packet': alt['post']['mj_per_packet'], 'updates': alt['online_updates'], 'changes': alt['changed_routes'], 'v69_prequential_mae': alt['prequential_v69_mae_mj'], 'v70_prequential_mae': alt['prequential_v70_mae_mj'], 'v69_post': base['post'], 'v70_post': alt['post']})

    def avg(k):
        return round(statistics.mean((r[k] for r in rows)), 6)
    stationary = [r for r in rows if r['scenario'] == 'stationary']
    nonstationary = [r for r in rows if r['scenario'] != 'stationary']
    observed = [r for r in rows if r['v70_prequential_mae'] is not None]
    return {'topologies': len(rows), 'rounds': rounds, 'shift_round': shift_round + 1, 'prequential_evaluated_topologies': len(observed), 'prequential_v69_mae_mj': round(statistics.mean((r['v69_prequential_mae'] for r in observed)), 6) if observed else None, 'prequential_v70_mae_mj': round(statistics.mean((r['v70_prequential_mae'] for r in observed)), 6) if observed else None, 'avg_v69_packets': avg('v69_packets'), 'avg_v70_packets': avg('v70_packets'), 'avg_v69_mj_packet': avg('v69_mj_packet'), 'avg_v70_mj_packet': avg('v70_mj_packet'), 'avg_v69_post_packets': avg('v69_post_packets'), 'avg_v70_post_packets': avg('v70_post_packets'), 'avg_v69_post_mj_packet': avg('v69_post_mj_packet'), 'avg_v70_post_mj_packet': avg('v70_post_mj_packet'), 'avg_v69_alive': avg('v69_alive'), 'avg_v70_alive': avg('v70_alive'), 'stationary_false_alarms': sum((r['alert_round'] is not None for r in stationary)), 'stationary_topologies': len(stationary), 'drift_detected': sum((r['alert_round'] is not None for r in nonstationary)), 'drift_topologies': len(nonstationary), 'false_early_alarms': sum((r['alert_round'] is not None and r['alert_round'] < r['true_shift_round'] for r in nonstationary)), 'total_updates': sum((r['updates'] for r in rows)), 'updated_topologies': sum((r['updates'] > 0 for r in rows)), 'total_changes': sum((r['changes'] for r in rows)), 'nondegrading_post_delivery': sum((r['v70_post_packets'] >= r['v69_post_packets'] for r in rows)), 'nondegrading_post_energy': sum((r['v70_post_mj_packet'] <= r['v69_post_mj_packet'] for r in rows)), 'rows': rows}
