"""Forward-only synthetic WSN simulator for V72, paired with frozen V69.

Environment owns the traffic trace, never passing unobserved rows to policy.
Actual-v69 rerouting changes counted only if selected V72 parents differ.
"""
from __future__ import annotations
from collections import Counter, defaultdict
import statistics
from v68_core import make_network, edge_tx, RX
from v69_data import HISTORY, source_paths
from v69_policy import decide
from v70_online import OnlineRidge, register_pending, mature_pending
from v70_stream import make_trace, STREAM_SCENARIOS
from v71_ensemble import EnsembleConfig, EnsembleDriftMonitor
from v72_guard import choose, GuardConfig
from v72_pareto import SearchConfig
ROUNDS = 44
SHIFT = 21

def simulate(seed, scenario, model, calibration, rounds=ROUNDS, shift_round=SHIFT, detector_cfg=None, search_cfg=None, guard_cfg=None):
    if scenario not in STREAM_SCENARIOS:
        raise ValueError('Unsupported traffic scenario')
    if rounds < 12 or not 0 < shift_round < rounds:
        raise ValueError('Invalid simulation length')
    net = make_network(seed)
    battery = net.batteries.copy()
    hidden = make_trace(seed, len(battery), scenario, rounds, shift_round)
    completed = []
    learner = OnlineRidge(model)
    pending = []
    monitor = EnsembleDriftMonitor(hidden[:HISTORY], detector_cfg)
    alerts = []
    changes = accepts = 0
    attempted_alt = 0
    pareto_options = 0
    delivered = generated = 0
    energy = 0.0
    first_death = None
    pre = {'delivered': 0, 'generated': 0, 'energy_mj': 0.0}
    post = {'delivered': 0, 'generated': 0, 'energy_mj': 0.0}
    decisions = []
    logs = []
    reasons = Counter()
    selected_changes = 0
    for t in range(rounds):
        pending, matured = mature_pending(learner, net, pending, completed)
        if monitor.inspect(completed, t):
            alerts.append(t)
        history = (hidden[:HISTORY] + completed)[-HISTORY:]
        frozen, base_info = decide(net, battery, history, model, calibration, seed * 1009 + t)
        tree = frozen
        if not alerts:
            info = {'accepted': False, 'changed_nodes': 0, 'reason': 'no_confirmed_ensemble_drift', 'unique_alternatives': 0, 'pareto_candidates': 0}
        else:
            online_mae = statistics.mean(learner.prequential_online_errors) if learner.prequential_online_errors else None
            frozen_mae = statistics.mean(learner.prequential_v69_errors) if learner.prequential_v69_errors else None
            tree, info = choose(net, battery, history, frozen, model, learner.checkpoint(), calibration, seed * 1009 + t, updates=learner.updates, online_mae=online_mae, frozen_mae=frozen_mae, search_cfg=search_cfg, guard_cfg=guard_cfg)
            pending.append(register_pending(net, tree, history, t, model, learner))
        actually_changed = sum((tree.get(i) != frozen.get(i) for i in range(1, len(battery))))
        if actually_changed != info['changed_nodes']:
            raise AssertionError('V72 phantom route changes versus actually selected V69 route')
        if bool(actually_changed) != info['accepted']:
            raise AssertionError('V72 acceptance and actual policy route discrepancy')
        accepts += bool(info['accepted'])
        changes += actually_changed
        attempted_alt += int(info.get('unique_alternatives', 0) > 0)
        pareto_options += info.get('pareto_candidates', 0)
        reasons[info['reason']] += 1
        row = hidden[HISTORY + t]
        bucket = pre if t < shift_round else post
        round_energy = 0.0
        round_delivery = 0
        paths = source_paths(net, tree)
        for src in range(1, len(battery)):
            if not row[src]:
                continue
            generated += 1
            bucket['generated'] += 1
            if battery[src] <= 1e-12 or src not in paths:
                continue
            debit = defaultdict(float)
            for u, v in paths[src]:
                debit[u] += edge_tx(net.edges[u][v])
                if v != 0:
                    debit[v] += RX
            feasible = all((battery[u] + 1e-12 >= cost for u, cost in debit.items()))
            for u, cost in debit.items():
                spent = min(battery[u], cost)
                battery[u] -= spent
                round_energy += spent
            if feasible:
                delivered += 1
                bucket['delivered'] += 1
                round_delivery += 1
        completed.append(row)
        energy += round_energy
        bucket['energy_mj'] += round_energy
        alive = sum((b > 1e-12 for b in battery[1:]))
        if first_death is None and alive < len(battery) - 1:
            first_death = t + 1
        decisions.append({'round': t + 1, 'accepted': bool(info['accepted']), 'changed_nodes': actually_changed, 'reason': info['reason'], 'unique_alternatives': info.get('unique_alternatives', 0), 'pareto_candidates': info.get('pareto_candidates', 0)})
        logs.append({'round': t + 1, 'period': 'pre' if t < shift_round else 'post', 'delivered': round_delivery, 'generated': sum(row[1:]), 'energy_mj': round(round_energy, 6), 'alive': alive, 'ensemble_alert': t in alerts, 'online_updates': learner.updates, 'matured_this_round': len(matured), 'decision': info['reason'], 'changed_nodes': actually_changed, 'pareto_candidates': info.get('pareto_candidates', 0)})
    for b in (pre, post):
        b['energy_mj'] = round(b['energy_mj'], 6)
        b['mj_per_packet'] = round(b['energy_mj'] / max(1, b['delivered']), 6)
    return {'seed': seed, 'scenario': scenario, 'policy': 'v72_pareto_shadow', 'rounds': rounds, 'true_shift_round': shift_round + 1 if scenario != 'stationary' else None, 'detected_round': alerts[0] + 1 if alerts else None, 'delivered': delivered, 'generated': generated, 'energy_mj': round(energy, 6), 'energy_per_packet': round(energy / max(1, delivered), 6), 'alive_end': sum((x > 1e-12 for x in battery[1:])), 'first_death_round': first_death, 'accepted_rounds': accepts, 'changed_routes': changes, 'aco_attempt_rounds': attempted_alt, 'pareto_options_total': pareto_options, 'online_updates': learner.updates, 'matured_starts': learner.matured_starts, 'prequential_frozen_mae_mj': round(statistics.mean(learner.prequential_v69_errors), 6) if learner.prequential_v69_errors else None, 'prequential_online_mae_mj': round(statistics.mean(learner.prequential_online_errors), 6) if learner.prequential_online_errors else None, 'decision_counts': dict(reasons), 'pre': pre, 'post': post, 'log': logs, 'decisions': decisions}

def compare(seeds, model, calibration, rounds=ROUNDS, shift_round=SHIFT, detector_cfg=None, search_cfg=None, guard_cfg=None):
    from v70_simulator import simulate as old_sim
    from v71_simulator import simulate as prev_sim
    rows = []
    for idx, seed in enumerate(seeds):
        scenario = STREAM_SCENARIOS[idx % len(STREAM_SCENARIOS)]
        baseline = old_sim(seed, scenario, 'v69_fixed', model, calibration, rounds, shift_round)
        v71 = prev_sim(seed, scenario, 'v71_ensemble', model, calibration, rounds, shift_round, detector_cfg)
        v72 = simulate(seed, scenario, model, calibration, rounds, shift_round, detector_cfg, search_cfg, guard_cfg)
        assert baseline['generated'] == v71['generated'] == v72['generated']
        assert baseline['pre']['generated'] == v72['pre']['generated']
        rows.append({'seed': seed, 'scenario': scenario, 'v69_packets': baseline['delivered'], 'v71_packets': v71['delivered'], 'v72_packets': v72['delivered'], 'v69_post_packets': baseline['post']['delivered'], 'v71_post_packets': v71['post']['delivered'], 'v72_post_packets': v72['post']['delivered'], 'v69_post_mj_packet': baseline['post']['mj_per_packet'], 'v71_post_mj_packet': v71['post']['mj_per_packet'], 'v72_post_mj_packet': v72['post']['mj_per_packet'], 'v69_alive': baseline['alive_end'], 'v71_alive': v71['alive_end'], 'v72_alive': v72['alive_end'], 'v69_first_death': baseline['first_death_round'], 'v72_first_death': v72['first_death_round'], 'v72_alert_round': v72['detected_round'], 'v72_updates': v72['online_updates'], 'v72_route_change_rounds': v72['accepted_rounds'], 'v72_changed_nodes': v72['changed_routes'], 'v72_aco_attempt_rounds': v72['aco_attempt_rounds'], 'v72_pareto_options': v72['pareto_options_total']})
    avg = lambda key: round(statistics.mean((r[key] for r in rows)), 6)
    drifts = [r for r in rows if r['scenario'] != 'stationary']
    stationary = [r for r in rows if r['scenario'] == 'stationary']
    summary = {'topologies': len(rows), 'rounds': rounds, 'shift_round': shift_round + 1, 'drift_topologies': len(drifts), 'stationary_topologies': len(stationary), 'v72_detected_drift': sum((r['v72_alert_round'] is not None for r in drifts)), 'v72_stationary_alerts': sum((r['v72_alert_round'] is not None for r in stationary)), 'v72_updated_topologies': sum((r['v72_updates'] > 0 for r in rows)), 'v72_total_updates': sum((r['v72_updates'] for r in rows)), 'v72_route_change_rounds': sum((r['v72_route_change_rounds'] for r in rows)), 'v72_changed_parent_nodes': sum((r['v72_changed_nodes'] for r in rows)), 'v72_topologies_with_real_changes': sum((r['v72_route_change_rounds'] > 0 for r in rows)), 'v72_aco_attempt_rounds': sum((r['v72_aco_attempt_rounds'] for r in rows)), 'v72_pareto_options_total': sum((r['v72_pareto_options'] for r in rows)), 'v72_post_delivery_nonworse_pairs': sum((r['v72_post_packets'] >= r['v69_post_packets'] for r in rows)), 'v72_post_energy_nonworse_pairs': sum((r['v72_post_mj_packet'] <= r['v69_post_mj_packet'] for r in rows)), 'v72_alive_nonworse_pairs': sum((r['v72_alive'] >= r['v69_alive'] for r in rows))}
    for metric in ('packets', 'post_packets', 'post_mj_packet', 'alive'):
        for version in ('v69', 'v71', 'v72'):
            summary[f'avg_{version}_{metric}'] = avg(f'{version}_{metric}')
    summary['rows'] = rows
    return summary
