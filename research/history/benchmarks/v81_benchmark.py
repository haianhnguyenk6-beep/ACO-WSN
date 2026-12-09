"""V81 evaluation: freeze -> independent risk calibration -> validation -> seal -> holdout.

Physical topology is the unit of independence. Risk calibration is descriptive
screening of V79 behavior on new synthetic topologies, not a WSN guarantee.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, shutil, statistics
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v80_benchmark import verify_seal as verify_v80_seal, protocol as previous_protocol
from v80_simulator import simulate as simulate_v80
from v80_safe_pareto import ParetoConfig, validate_calibration
from v81_rotation import RotationConfig
from v81_simulator import simulate
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v80'
SEALED = ('protocol.json', 'model.json', 'calibration.json', 'calibration_risk.json', 'calibration_pairs.csv', 'calibration_manifest.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v80': 'v80_calibrated_pareto_shadow', 'v81': 'v81_relay_rotation_shadow'}
METRICS = ('delivered', 'mj_packet', 'post_delivered', 'post_mj_packet', 'alive_end', 'connected_end', 'service_rounds_75', 'post_service_rounds_75', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round', 'longest_good_service_streak', 'longest_post_good_service_streak')

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def write(p, obj):
    Path(p).write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')

def protocol():
    old = previous_protocol()
    return {'version': 'V81', 'title': 'Predictive Service Continuity & Risk-Constrained Relay Rotation', 'source': 'V80 frozen checkpoint; V80 screening risk used only for independent V81 risk-calibration baselines', 'historical_seeds': sorted(set(old['historical_seeds'] + old['development_seeds'] + old['validation_seeds'] + old['holdout_seeds'])), 'development_seeds': list(range(12300, 12308)), 'risk_calibration_seeds': list(range(12400, 12424)), 'validation_seeds': list(range(12500, 12524)), 'holdout_seeds': list(range(12600, 12624)), 'rounds': 44, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v80_cfg': asdict(ParetoConfig()), 'v81_cfg': asdict(RotationConfig()), 'risk_algorithm': {'confidence': 0.8, 'empirical_quantile_alpha': 0.2, 'definition': 'One topology one outcome; V80 paired harms used to fit independent V81 heuristic risk screen'}, 'gate': {'min_topologies_with_changes': 4, 'min_accepted_rounds': 8, 'min_fault_service_nondegrading_pairs': 15, 'min_fault_delivery_nondegrading_pairs': 15, 'min_mean_service_gain_rounds': 0.15, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio_vs_v69': 1.003, 'max_mean_post_energy_ratio_vs_v80': 1.003, 'min_mean_connected_ratio': 1.0, 'min_mean_sink_alive_ratio': 1.0, 'min_mean_longest_streak_delta': 0.0, 'min_mean_first_three_low_delta': 0.0}, 'limitations': ['Calibration of a prior policy is not route-conditional coverage', 'No real-radio, hardware, or external validity claim', 'Topology and its fault modes are not independent replicates', 'Validation selection is sealed before holdout; no retuning after holdout']}

def check_splits(p):
    seen = set(p['historical_seeds'])
    for key in ('development_seeds', 'risk_calibration_seeds', 'validation_seeds', 'holdout_seeds'):
        values = p[key]
        if len(values) != len(set(values)) or any((x in seen for x in values)):
            raise ValueError('Seed collision: ' + key)
        seen.update(values)
    return True

def _pair_rows(seeds, model, calibration, cfg):
    rows = []
    for i, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
        mode = FAULT_MODES[i % len(FAULT_MODES)]
        b = simulate_v80(seed, traffic, mode, 'v69_reactive', model, calibration, cfg['rounds'])
        v = simulate_v80(seed, traffic, mode, 'v80_calibrated_pareto_shadow', model, calibration, cfg['rounds'], ParetoConfig(**cfg['v80_cfg']), risk_calibration=read(SOURCE / 'calibration_risk.json'))
        if b['generated'] != v['generated'] or b['post_attempted'] != v['post_attempted']:
            raise AssertionError('Calibration traffic mismatch')
        if [(e['round'], e['failed_nodes']) for e in b['fault_events']] != [(e['round'], e['failed_nodes']) for e in v['fault_events']]:
            raise AssertionError('Calibration fault mismatch')
        rows.append({'seed': seed, 'traffic': traffic, 'fault_mode': mode, 'fault_count': b['fault_count'], 'v69_post_service_rounds': b['post_service_rounds_75'], 'v80_post_service_rounds': v['post_service_rounds_75'], 'v69_post_delivered': b['post_delivered'], 'v80_post_delivered': v['post_delivered'], 'v69_post_mj_packet': b['post_mj_packet'], 'v80_post_mj_packet': v['post_mj_packet'], 'v80_changed_rounds': v['accepted_rounds']})
    return rows

def _empirical_upper_quantile(values, alpha=0.2):
    if not values:
        raise ValueError('Empty calibration sample')
    if not 0 < alpha < 1:
        raise ValueError('Invalid alpha')
    n = len(values)
    rank = math.ceil((n + 1) * (1 - alpha))
    if rank > n:
        raise ValueError('Need more calibration topologies for requested rank')
    return sorted(map(float, values))[rank - 1]

def _wilson_upper(k, n, z=1.28155156554):
    if n < 1 or not 0 <= k <= n:
        raise ValueError('Invalid risk sample')
    p = k / n
    z2 = z * z
    d = 1 + z2 / n
    return min(1.0, (p + z2 / (2 * n) + z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))) / d)

def fit_risk(rows, alpha=0.2):
    faulty = [r for r in rows if r['fault_count'] > 0]
    if len(faulty) < 10:
        raise ValueError('Too few independent fault topologies')
    services = [max(0, r['v69_post_service_rounds'] - r['v80_post_service_rounds']) for r in faulty]
    packets = [max(0.0, (r['v69_post_delivered'] - r['v80_post_delivered']) / max(1, r['v69_post_delivered'])) for r in faulty]
    q_service = _empirical_upper_quantile(services, alpha)
    q_packets = _empirical_upper_quantile(packets, alpha)
    bad = sum((s > 0 or p > 0 for s, p in zip(services, packets)))
    wilson = _wilson_upper(bad, len(faulty))
    cap = max(0.018, min(0.1, 0.12 * (1 - 0.55 * wilson) - 0.012 * min(3.0, q_service) - 0.8 * q_packets))
    energy_floor = round(0.001 + 0.003 * wilson, 6)
    out = {'version': 'V81', 'n_calibration_topologies': len(rows), 'n_fault_topologies': len(faulty), 'bad_pair_topologies': bad, 'risk_rate_observed': round(bad / len(faulty), 6), 'risk_rate_wilson_upper': round(wilson, 6), 'service_loss_quantile_rounds': q_service, 'packet_loss_quantile_fraction': round(q_packets, 6), 'max_virtual_loss': round(cap, 6), 'min_energy_gain': energy_floor, 'alpha': alpha, 'confidence': 0.8, 'method': 'Empirical one-sided topology-quantile + Wilson bound from prior V80 trajectories; V81 screening heuristic', 'caveat': 'Not route-specific conditional risk calibration; no fault-free or real-radio guarantee'}
    validate_calibration(out)
    return out

def compare(seeds, model, calibration, p, risk):
    validate_calibration(risk)
    rows = []
    for i, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[i % len(FAULT_MODES)]
        outcomes = {}
        for key, arm in ARMS.items():
            cfg = ParetoConfig(**p['v80_cfg']) if key == 'v80' else RotationConfig(**p['v81_cfg']) if key == 'v81' else None
            outcomes[key] = simulate(seed, traffic, fault, arm, model, calibration, p['rounds'], cfg, risk_calibration=read(SOURCE / 'calibration_risk.json') if key == 'v80' else risk if key == 'v81' else None)
        base = outcomes['v69']
        if len({o['generated'] for o in outcomes.values()}) != 1:
            raise AssertionError('Traffic mismatch')
        if len({o['post_attempted'] for o in outcomes.values()}) != 1:
            raise AssertionError('Post traffic mismatch')
        signature = lambda a: [(e['round'], e['failed_nodes']) for e in a['fault_events']]
        if any((signature(a) != signature(base) for a in outcomes.values())):
            raise AssertionError('Fault mismatch')
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': base['fault_count']}
        for key, res in outcomes.items():
            for met in METRICS:
                row[f'{key}_{met}'] = res[met]
            row[f'{key}_accepted_rounds'] = res['accepted_rounds']
            row[f'{key}_changed_parent_nodes'] = res['changed_parent_nodes']
            row[f'{key}_search_rounds'] = res['repair_search_rounds']
        rows.append(row)
    faulty = [r for r in rows if r['fault_count'] > 0]
    avg = lambda rr, key: round(statistics.mean((r[key] for r in rr)), 7) if rr else 0.0
    out = {'topologies': len(rows), 'fault_topologies': len(faulty), 'no_fault_topologies': len(rows) - len(faulty), 'true_policy_changes': sum((r['v81_accepted_rounds'] for r in rows)), 'topologies_with_changes': sum((r['v81_accepted_rounds'] > 0 for r in rows)), 'changed_parents_total': sum((r['v81_changed_parent_nodes'] for r in rows)), 'fault_service_nondegrading_pairs': sum((r['v81_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in faulty)), 'fault_delivery_nondegrading_pairs': sum((r['v81_post_delivered'] >= r['v69_post_delivered'] for r in faulty)), 'fault_energy_nondegrading_pairs': sum((r['v81_post_mj_packet'] <= r['v69_post_mj_packet'] for r in faulty))}
    for group, rr in (('all', rows), ('fault', faulty)):
        for arm in ARMS:
            for met in METRICS:
                out[f'avg_{group}_{arm}_{met}'] = avg(rr, f'{arm}_{met}')
    out['rows'] = rows
    return out

def bootstrap(rows, seed, draws=2500):
    if not rows:
        return {}
    idx = np.random.default_rng(seed).integers(0, len(rows), size=(draws, len(rows)))
    out = {}
    for met in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'longest_post_good_service_streak', 'first_three_low_service_round', 'sink_neighbor_alive_mean', 'mean_post_connected'):
        dif = np.asarray([r[f'v81_{met}'] - r[f'v69_{met}'] for r in rows], dtype=float)
        means = dif[idx].mean(axis=1)
        out[met] = {'mean_v81_minus_v69': round(float(dif.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(means, 0.025)), 7), round(float(np.quantile(means, 0.975)), 7)]}
    return out

def select(v, g):
    ratio = lambda a, b: a / max(1e-12, b)
    checks = {'nontrivial_policy': v['true_policy_changes'] >= g['min_accepted_rounds'] and v['topologies_with_changes'] >= g['min_topologies_with_changes'], 'paired_service': v['fault_service_nondegrading_pairs'] >= g['min_fault_service_nondegrading_pairs'], 'paired_delivery': v['fault_delivery_nondegrading_pairs'] >= g['min_fault_delivery_nondegrading_pairs'], 'measured_service_gain': v['avg_fault_v81_post_service_rounds_75'] - v['avg_fault_v69_post_service_rounds_75'] >= g['min_mean_service_gain_rounds'], 'mean_delivery_ratio': ratio(v['avg_fault_v81_post_delivered'], v['avg_fault_v69_post_delivered']) >= g['min_mean_post_delivery_ratio'], 'energy_vs_v69': ratio(v['avg_fault_v81_post_mj_packet'], v['avg_fault_v69_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v69'], 'energy_vs_v80': ratio(v['avg_fault_v81_post_mj_packet'], v['avg_fault_v80_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v80'], 'connectivity': ratio(v['avg_fault_v81_mean_post_connected'], v['avg_fault_v69_mean_post_connected']) >= g['min_mean_connected_ratio'], 'sink_relay_survival': ratio(v['avg_fault_v81_sink_neighbor_alive_mean'], v['avg_fault_v69_sink_neighbor_alive_mean']) >= g['min_mean_sink_alive_ratio'], 'longest_streak': v['avg_fault_v81_longest_post_good_service_streak'] - v['avg_fault_v69_longest_post_good_service_streak'] >= g['min_mean_longest_streak_delta'], 'service_collapse_onset': v['avg_fault_v81_first_three_low_service_round'] - v['avg_fault_v69_first_three_low_service_round'] >= g['min_mean_first_three_low_delta']}
    approved = all(checks.values())
    return {'approved': approved, 'selected_policy': 'v81_relay_rotation' if approved else 'v69_reactive_fallback', 'checks': checks, 'stage': 'Frozen validation decision; holdout cannot revise.', 'warning': 'This is synthetic simulation screening, not a safety guarantee.'}

def _verify_calibration(folder):
    folder = Path(folder)
    lock = read(folder / 'calibration_manifest.json')
    names = ('protocol.json', 'model.json', 'calibration.json', 'calibration_risk.json', 'calibration_pairs.csv')
    if set(lock.get('sha256', {})) != set(names):
        raise ValueError('Incomplete calibration seal')
    for name in names:
        if sha(folder / name) != lock['sha256'][name]:
            raise ValueError('Calibration changed: ' + name)
    validate_calibration(read(folder / 'calibration_risk.json'))
    proto = read(folder / 'protocol.json')
    verify_v80_seal(SOURCE)
    if sha(SOURCE / 'calibration_risk.json') != proto['v80_risk_sha256']:
        raise ValueError('Inherited V80 risk was altered')
    return True

def _seal(folder):
    return {'version': 'V81', 'sha256': {n: sha(folder / n) for n in SEALED}}

def verify_seal(folder):
    folder = Path(folder)
    lock = read(folder / 'seal_manifest.json')
    if lock.get('version') != 'V81' or set(lock.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V81 seal')
    for name in SEALED:
        if sha(folder / name) != lock['sha256'][name]:
            raise ValueError('V81 seal mismatch: ' + name)
    _verify_calibration(folder)
    return True

def freeze(folder):
    folder = Path(folder)
    if folder.exists():
        raise RuntimeError('Output exists; use a fresh folder')
    verify_v80_seal(SOURCE)
    p = protocol()
    check_splits(p)
    p['v80_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    p['v80_risk_sha256'] = sha(SOURCE / 'calibration_risk.json')
    for name in ('model.json', 'calibration.json'):
        p['source_' + name + '_sha256'] = sha(SOURCE / name)
    folder.mkdir(parents=True)
    write(folder / 'protocol.json', p)
    for name in ('model.json', 'calibration.json'):
        shutil.copy2(SOURCE / name, folder / name)
    print('V81 FROZEN protocol, model, seeds and gates', flush=True)

def calibrate(folder):
    folder = Path(folder)
    if (folder / 'calibration_manifest.json').exists() or (folder / 'validation.json').exists():
        raise RuntimeError('Calibration already exists or validation started')
    p = read(folder / 'protocol.json')
    check_splits(p)
    verify_v80_seal(SOURCE)
    if sha(SOURCE / 'calibration_risk.json') != p['v80_risk_sha256']:
        raise ValueError('V80 source risk changed')
    for name in ('model.json', 'calibration.json'):
        if sha(folder / name) != p['source_' + name + '_sha256']:
            raise ValueError('Checkpoint changed')
    rows = _pair_rows(p['risk_calibration_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p)
    fitted = fit_risk(rows, p['risk_algorithm']['empirical_quantile_alpha'])
    write(folder / 'calibration_risk.json', fitted)
    with (folder / 'calibration_pairs.csv').open('w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    names = ('protocol.json', 'model.json', 'calibration.json', 'calibration_risk.json', 'calibration_pairs.csv')
    write(folder / 'calibration_manifest.json', {'sha256': {n: sha(folder / n) for n in names}})
    print('V81 CALIBRATED:', fitted, flush=True)

def validate(folder):
    folder = Path(folder)
    if (folder / 'validation.json').exists() or (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already exists')
    _verify_calibration(folder)
    p = read(folder / 'protocol.json')
    check_splits(p)
    v = compare(p['validation_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p, read(folder / 'calibration_risk.json'))
    v['fault_bootstrap'] = bootstrap([r for r in v['rows'] if r['fault_count'] > 0], 800080)
    write(folder / 'validation.json', v)
    write(folder / 'selection.json', select(v, p['gate']))
    write(folder / 'seal_manifest.json', _seal(folder))
    print('V81 VALIDATION:', {k: v[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V81 SELECTION:', read(folder / 'selection.json'), flush=True)

def holdout(folder):
    folder = Path(folder)
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already exists')
    verify_seal(folder)
    p = read(folder / 'protocol.json')
    check_splits(p)
    h = compare(p['holdout_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p, read(folder / 'calibration_risk.json'))
    h['fault_bootstrap'] = bootstrap([r for r in h['rows'] if r['fault_count'] > 0], 800081)
    decision = read(folder / 'selection.json')
    h['deployed_policy'] = decision['selected_policy']
    h['deployed_metrics_arm'] = 'v81' if decision['approved'] else 'v69'
    h['note'] = 'Holdout has no role in choosing risk budget, thresholds or policy.'
    write(folder / 'holdout.json', h)
    for stage in ('validation', 'holdout'):
        rows = read(folder / (stage + '.json'))['rows']
        with (folder / (stage + '_pairs.csv')).open('w', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print('V81 HOLDOUT:', {k: h[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V81 CI:', h['fault_bootstrap'], flush=True)

def main():
    pa = argparse.ArgumentParser()
    pa.add_argument('--phase', choices=('all', 'freeze', 'calibration', 'validation', 'holdout'), default='all')
    pa.add_argument('--out', type=Path, default=ROOT / 'outputs_v81')
    a = pa.parse_args()
    if a.phase in ('all', 'freeze'):
        freeze(a.out)
    if a.phase in ('all', 'calibration'):
        calibrate(a.out)
    if a.phase in ('all', 'validation'):
        validate(a.out)
    if a.phase in ('all', 'holdout'):
        holdout(a.out)
if __name__ == '__main__':
    main()
