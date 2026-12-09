"""Paired V69 vs shadow V70 vs ensemble-guarded V71, simulator-only experiment.

The whole generated traffic trace is PRIVATE to the simulator. All routing,
monitoring and online updates consume completed telemetry prefixes exclusively.
A shared trace is used for the three arms per topology (paired comparison).
"""
from __future__ import annotations
from collections import defaultdict, Counter
import statistics
from v68_core import make_network, edge_tx, RX
from v69_data import HISTORY, HORIZON, source_paths
from v69_policy import decide
from v70_stream import STREAM_SCENARIOS, make_trace
from v70_online import OnlineRidge, register_pending, mature_pending
from v71_ensemble import EnsembleConfig, EnsembleDriftMonitor
from v71_guard import prospective_guard
ROUNDS = 44
SHIFT = 21

def simulate(seed: int, scenario: str, policy: str, model: dict, calibration: dict, rounds: int=ROUNDS, shift_round: int=SHIFT, detector_cfg: EnsembleConfig | None=None):
    if policy != 'v71_ensemble':
        raise ValueError('Unsupported V71 simulation policy')
    if scenario not in STREAM_SCENARIOS:
        raise ValueError('Bad scenario')
    if rounds < 12 or not 0 < shift_round < rounds:
        raise ValueError('Invalid rounds or drift round')
    net = make_network(seed)
    batteries = net.batteries.copy()
    hidden_trace = make_trace(seed, len(batteries), scenario, rounds, shift_round)
    completed = []
    monitor = EnsembleDriftMonitor(hidden_trace[:HISTORY], detector_cfg)
    learner = OnlineRidge(model)
    pending = []
    delivered = generated = accepts = changes = 0
    energy = 0.0
    first_death = None
    pre = {'delivered': 0, 'generated': 0, 'energy_mj': 0.0}
    post = {'delivered': 0, 'generated': 0, 'energy_mj': 0.0}
    log = []
    decisions = []
    alert_round = None
    reasons = Counter()
    for t in range(rounds):
        pending, matured = mature_pending(learner, net, pending, completed)
        if monitor.inspect(completed, t):
            alert_round = t
        history = (hidden_trace[:HISTORY] + completed)[-HISTORY:]
        fixed_tree, fixed_info = decide(net, batteries, history, model, calibration, seed * 1009 + t)
        if alert_round is None:
            tree = fixed_tree
            info = {'accepted': False, 'changed_nodes': 0, 'reason': 'v69_no_ensemble_alert'}
        else:
            if len(learner.prequential_online_errors):
                online_mae = statistics.mean(learner.prequential_online_errors)
                frozen_mae = statistics.mean(learner.prequential_v69_errors)
            else:
                online_mae = frozen_mae = None
            candidate, info = prospective_guard(net, batteries, history, model, learner.checkpoint(), calibration, seed * 1009 + t, updates=learner.updates, online_mae=online_mae, frozen_mae=frozen_mae, baseline_tree=fixed_tree)
            tree = candidate
            pending.append(register_pending(net, tree, history, t, model, learner))
        accepts += int(info['accepted'])
        changes += int(info['changed_nodes'])
        reasons[info['reason']] += 1
        row = hidden_trace[HISTORY + t]
        stats = pre if t < shift_round else post
        round_energy = 0.0
        round_packets = 0
        paths = source_paths(net, tree)
        for src in range(1, len(batteries)):
            if not row[src]:
                continue
            generated += 1
            stats['generated'] += 1
            if batteries[src] <= 1e-12 or src not in paths:
                continue
            debit = defaultdict(float)
            for u, v in paths[src]:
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
                stats['delivered'] += 1
                round_packets += 1
        completed.append(row)
        energy += round_energy
        stats['energy_mj'] += round_energy
        alive = sum((x > 1e-12 for x in batteries[1:]))
        if first_death is None and alive < len(batteries) - 1:
            first_death = t + 1
        log.append({'round': t + 1, 'period': 'pre' if t < shift_round else 'post', 'generated': sum(row[1:]), 'delivered': round_packets, 'energy_mj': round(round_energy, 6), 'alive': alive, 'ensemble_votes': sum(monitor.last_votes.values()), 'ensemble_scores': {k: round(v, 5) for k, v in monitor.last_scores.items()}, 'ensemble_alert': bool(alert_round == t), 'online_updates': learner.updates, 'matured_this_round': len(matured), 'changed_nodes': info['changed_nodes'], 'decision': info['reason']})
        decisions.append({'round': t + 1, 'accepted': info['accepted'], 'changed_nodes': info['changed_nodes'], 'reason': info['reason']})
    for obj in (pre, post):
        obj['energy_mj'] = round(obj['energy_mj'], 6)
        obj['mj_per_packet'] = round(obj['energy_mj'] / max(1, obj['delivered']), 6)
    return {'seed': seed, 'scenario': scenario, 'policy': policy, 'rounds': rounds, 'true_shift_round': shift_round + 1 if scenario != 'stationary' else None, 'detected_round': alert_round + 1 if alert_round is not None else None, 'detected_delay': alert_round - shift_round if alert_round is not None and scenario != 'stationary' else None, 'max_ensemble_votes': monitor.max_votes, 'max_detector_scores': {k: round(v, 5) for k, v in monitor.max_scores.items()}, 'delivered': delivered, 'generated': generated, 'energy_mj': round(energy, 6), 'energy_per_packet': round(energy / max(1, delivered), 6), 'alive_end': sum((x > 1e-12 for x in batteries[1:])), 'first_death_round': first_death, 'accepted_rounds': accepts, 'changed_routes': changes, 'online_updates': learner.updates, 'online_examples': learner.examples, 'prequential_v69_mae_mj': round(statistics.mean(learner.prequential_v69_errors), 6) if learner.prequential_v69_errors else None, 'prequential_online_mae_mj': round(statistics.mean(learner.prequential_online_errors), 6) if learner.prequential_online_errors else None, 'matured_starts': learner.matured_starts, 'decision_counts': dict(reasons), 'pre': pre, 'post': post, 'log': log, 'decisions': decisions}

def compare(seeds: list[int], model: dict, calibration: dict, rounds: int=ROUNDS, shift_round: int=SHIFT, detector_cfg: EnsembleConfig | None=None):
    from v70_simulator import simulate as simulate_v70
    rows = []
    for idx, seed in enumerate(seeds):
        scenario = STREAM_SCENARIOS[idx % 4]
        b = simulate_v70(seed, scenario, 'v69_fixed', model, calibration, rounds, shift_round)
        old = simulate_v70(seed, scenario, 'v70_adaptive', model, calibration, rounds, shift_round)
        new = simulate(seed, scenario, 'v71_ensemble', model, calibration, rounds, shift_round, detector_cfg)
        assert b['generated'] == old['generated'] == new['generated']
        assert b['post']['generated'] == old['post']['generated'] == new['post']['generated']
        rows.append({'seed': seed, 'scenario': scenario, 'true_shift_round': new['true_shift_round'], 'v70_alert_round': old['detected_round'], 'v71_alert_round': new['detected_round'], 'v69_packets': b['delivered'], 'v70_packets': old['delivered'], 'v71_packets': new['delivered'], 'v69_post_packets': b['post']['delivered'], 'v70_post_packets': old['post']['delivered'], 'v71_post_packets': new['post']['delivered'], 'v69_post_mj_packet': b['post']['mj_per_packet'], 'v70_post_mj_packet': old['post']['mj_per_packet'], 'v71_post_mj_packet': new['post']['mj_per_packet'], 'v69_alive': b['alive_end'], 'v70_alive': old['alive_end'], 'v71_alive': new['alive_end'], 'v70_updates': old['online_updates'], 'v71_updates': new['online_updates'], 'v70_changes': old['changed_routes'], 'v71_changes': new['changed_routes'], 'v71_accepted_rounds': new['accepted_rounds'], 'v71_prequential_v69_mae_mj': new['prequential_v69_mae_mj'], 'v71_prequential_online_mae_mj': new['prequential_online_mae_mj']})

    def avg(key):
        return round(statistics.mean((r[key] for r in rows)), 6)
    station = [r for r in rows if r['scenario'] == 'stationary']
    drift = [r for r in rows if r['scenario'] != 'stationary']
    mae = [r for r in rows if r['v71_prequential_online_mae_mj'] is not None]
    result = {'topologies': len(rows), 'rounds': rounds, 'shift_round': shift_round + 1}
    for metric in ('packets', 'post_packets', 'post_mj_packet', 'alive'):
        for version in ('v69', 'v70', 'v71'):
            if metric == 'packets' or metric == 'post_packets' or metric == 'post_mj_packet' or (metric == 'alive'):
                result[f'avg_{version}_{metric}'] = avg(f'{version}_{metric}')
    for version in ('v70', 'v71'):
        k = f'{version}_alert_round'
        result[f'{version}_drift_detected'] = sum((r[k] is not None for r in drift))
        result[f'{version}_stationary_false_alarms'] = sum((r[k] is not None for r in station))
        result[f'{version}_early_alarms'] = sum((r[k] is not None and r[k] < r['true_shift_round'] for r in drift))
        result[f'{version}_total_updates'] = sum((r[f'{version}_updates'] for r in rows))
        result[f'{version}_total_changes'] = sum((r[f'{version}_changes'] for r in rows))
    result.update({'drift_topologies': len(drift), 'stationary_topologies': len(station), 'v71_post_delivery_nonworse_pairs': sum((r['v71_post_packets'] >= r['v69_post_packets'] for r in rows)), 'v71_post_energy_nonworse_pairs': sum((r['v71_post_mj_packet'] <= r['v69_post_mj_packet'] for r in rows)), 'v71_alive_nonworse_pairs': sum((r['v71_alive'] >= r['v69_alive'] for r in rows)), 'v71_updated_topologies': sum((r['v71_updates'] > 0 for r in rows)), 'v71_accepted_rounds': sum((r['v71_accepted_rounds'] for r in rows)), 'v71_prequential_evaluated_topologies': len(mae), 'v71_prequential_v69_mae_mj': round(statistics.mean((r['v71_prequential_v69_mae_mj'] for r in mae)), 6) if mae else None, 'v71_prequential_online_mae_mj': round(statistics.mean((r['v71_prequential_online_mae_mj'] for r in mae)), 6) if mae else None, 'rows': rows})
    return result
