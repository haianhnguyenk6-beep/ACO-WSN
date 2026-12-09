"""V82 reproducible, topology-disjoint calibration/validation/holdout pipeline.

Pre-registered gates; V81 frozen risk and model; holdout is only opened after
validation seal. All samples are synthetic, no external validity implied.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, shutil, statistics
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v81_benchmark import verify_seal as verify_v81_seal, protocol as old_protocol
from v81_simulator import simulate as simulate_old
from v81_rotation import RotationConfig
from v82_stability import StabilityConfig, validate_stability_risk
from v82_simulator import simulate
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v81'
SEALED = ('protocol.json', 'model.json', 'calibration.json', 'calibration_risk.json', 'calibration_pairs.csv', 'calibration_manifest.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v81': 'v81_relay_rotation_shadow', 'v82': 'v82_service_stability_shadow'}
METRICS = ('delivered', 'mj_packet', 'post_delivered', 'post_mj_packet', 'alive_end', 'connected_end', 'service_rounds_75', 'post_service_rounds_75', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round', 'longest_good_service_streak', 'longest_post_good_service_streak')

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def write(p, obj):
    Path(p).write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')

def protocol():
    old = old_protocol()
    history = sorted(set(old['historical_seeds'] + old['development_seeds'] + old['risk_calibration_seeds'] + old['validation_seeds'] + old['holdout_seeds']))
    return {'version': 'V82', 'title': 'Service-Stability-Aware ACO & Adaptive Relay Lifetime Control', 'source': 'Frozen V81 model and V81 calibration; independent V82 stability-risk calibration', 'historical_seeds': history, 'development_seeds': list(range(12700, 12708)), 'risk_calibration_seeds': list(range(12800, 12824)), 'validation_seeds': list(range(12900, 12924)), 'holdout_seeds': list(range(13000, 13024)), 'rounds': 44, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v81_cfg': asdict(RotationConfig()), 'v82_cfg': asdict(StabilityConfig()), 'risk_algorithm': {'confidence': 0.8, 'empirical_quantile_alpha': 0.2, 'definition': 'Independent topology-level harms of V81 vs V69 used for V82 service-screen heuristic'}, 'gate': {'min_topologies_with_changes': 4, 'min_accepted_rounds': 8, 'min_fault_service_nondegrading_pairs': 15, 'min_fault_delivery_nondegrading_pairs': 15, 'min_mean_service_gain_rounds': 0.15, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio_vs_v69': 1.003, 'max_mean_post_energy_ratio_vs_v81': 1.003, 'min_mean_connected_ratio': 1.0, 'min_mean_sink_alive_ratio': 1.0, 'min_mean_longest_streak_delta': 0.0, 'min_mean_first_three_low_delta': 0.0}, 'limitations': ['Risk calibration is population-level and not route-conditional', 'No statistical service guarantee and no hardware/network measurements', 'Fault schedules on one physical topology are not independent', 'Holdout cannot tune stability thresholds or selection gate']}

def check_splits(p):
    seen = set(p['historical_seeds'])
    for key in ('development_seeds', 'risk_calibration_seeds', 'validation_seeds', 'holdout_seeds'):
        values = p[key]
        if len(values) != len(set(values)) or any((x in seen for x in values)):
            raise ValueError('Seed collision: ' + key)
        seen.update(values)
    return True

def _empirical_quantile(values, alpha=0.2):
    if not values or not 0 < alpha < 1:
        raise ValueError('Invalid calibration')
    k = math.ceil((len(values) + 1) * (1 - alpha))
    if k > len(values):
        raise ValueError('Not enough calibration observations')
    return sorted(map(float, values))[k - 1]

def _wilson_upper(k, n, z=1.28155156554):
    if n < 1 or not 0 <= k <= n:
        raise ValueError('Invalid risk sample')
    pp = k / n
    z2 = z * z
    d = 1 + z2 / n
    return min(1.0, (pp + z2 / (2 * n) + z * math.sqrt(pp * (1 - pp) / n + z2 / (4 * n * n))) / d)

def fit_stability(rows, alpha=0.2):
    faults = [r for r in rows if r['fault_count'] > 0]
    if len(faults) < 10:
        raise ValueError('Too few fault topologies')
    harms = [max(0.0, r['v69_post_service_rounds'] - r['v81_post_service_rounds']) for r in faults]
    loss = [max(0.0, (r['v69_post_delivered'] - r['v81_post_delivered']) / max(1, r['v69_post_delivered'])) for r in faults]
    bad = sum((x > 0 or y > 0 for x, y in zip(harms, loss)))
    risk_upper = _wilson_upper(bad, len(faults))
    q_service = _empirical_quantile(harms, alpha)
    q_delivery = _empirical_quantile(loss, alpha)
    service_budget = round(max(0.045, min(0.22, 0.16 * (1 - 0.5 * risk_upper) + 0.025 * min(2.0, q_service))), 6)
    delivery_budget = round(max(0.001, min(0.003, 0.003 * (1 - 0.3 * risk_upper) + 0.1 * q_delivery)), 6)
    result = {'version': 'V82', 'n_calibration_topologies': len(rows), 'n_fault_topologies': len(faults), 'bad_pair_topologies': bad, 'calibrated_bad_pair_rate': round(bad / len(faults), 6), 'risk_rate_wilson_upper': round(risk_upper, 6), 'observed_service_harm_quantile_rounds': q_service, 'observed_packet_harm_quantile_fraction': round(q_delivery, 6), 'service_budget_rounds': service_budget, 'delivery_budget_fraction': delivery_budget, 'alpha': alpha, 'confidence': 0.8, 'method': 'Empirical prior V81 loss quantile + Wilson topology-level rate, converted to heuristic V82 screening limits', 'caveat': 'Not route-conditional conformal coverage or WSN safety guarantee'}
    validate_stability_risk(result)
    return result

def _risk_pairs(seeds, model, calibration, p):
    rows = []
    risk = read(SOURCE / 'calibration_risk.json')
    for i, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[i % len(FAULT_MODES)]
        b = simulate_old(seed, traffic, fault, 'v69_reactive', model, calibration, p['rounds'])
        a = simulate_old(seed, traffic, fault, 'v81_relay_rotation_shadow', model, calibration, p['rounds'], RotationConfig(**p['v81_cfg']), risk_calibration=risk)
        if b['generated'] != a['generated'] or b['post_attempted'] != a['post_attempted']:
            raise AssertionError('Calibration traffic mismatch')
        sign = lambda x: [(e['round'], e['failed_nodes']) for e in x['fault_events']]
        if sign(b) != sign(a):
            raise AssertionError('Calibration fault mismatch')
        rows.append({'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': b['fault_count'], 'v69_post_service_rounds': b['post_service_rounds_75'], 'v81_post_service_rounds': a['post_service_rounds_75'], 'v69_post_delivered': b['post_delivered'], 'v81_post_delivered': a['post_delivered'], 'v69_post_mj_packet': b['post_mj_packet'], 'v81_post_mj_packet': a['post_mj_packet'], 'v81_accepted_rounds': a['accepted_rounds']})
    return rows

def compare(seeds, model, calibration, p, stability_risk):
    validate_stability_risk(stability_risk)
    v81risk = read(SOURCE / 'calibration_risk.json')
    rows = []
    for i, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[i % len(FAULT_MODES)]
        outcomes = {}
        for key, arm in ARMS.items():
            cfg = RotationConfig(**p['v81_cfg']) if key == 'v81' else StabilityConfig(**p['v82_cfg']) if key == 'v82' else None
            outcomes[key] = simulate(seed, traffic, fault, arm, model, calibration, p['rounds'], cfg, risk_calibration=v81risk if key != 'v69' else None, stability_calibration=stability_risk if key == 'v82' else None)
        b = outcomes['v69']
        if len({o['generated'] for o in outcomes.values()}) != 1 or len({o['post_attempted'] for o in outcomes.values()}) != 1:
            raise AssertionError('Traffic mismatch')
        sign = lambda x: [(e['round'], e['failed_nodes']) for e in x['fault_events']]
        if any((sign(o) != sign(b) for o in outcomes.values())):
            raise AssertionError('Fault mismatch')
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': b['fault_count']}
        for key, res in outcomes.items():
            for metric in METRICS:
                row[f'{key}_{metric}'] = res[metric]
            for metric, new in (('accepted_rounds', 'accepted_rounds'), ('changed_parent_nodes', 'changed_parent_nodes'), ('search_rounds', 'repair_search_rounds')):
                row[f'{key}_{metric}'] = res[new]
        rows.append(row)
    faulty = [r for r in rows if r['fault_count'] > 0]
    avg = lambda rr, key: round(statistics.mean((r[key] for r in rr)), 7) if rr else 0.0
    out = {'topologies': len(rows), 'fault_topologies': len(faulty), 'no_fault_topologies': len(rows) - len(faulty), 'true_policy_changes': sum((r['v82_accepted_rounds'] for r in rows)), 'topologies_with_changes': sum((r['v82_accepted_rounds'] > 0 for r in rows)), 'changed_parents_total': sum((r['v82_changed_parent_nodes'] for r in rows)), 'fault_service_nondegrading_pairs': sum((r['v82_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in faulty)), 'fault_delivery_nondegrading_pairs': sum((r['v82_post_delivered'] >= r['v69_post_delivered'] for r in faulty)), 'fault_energy_nondegrading_pairs': sum((r['v82_post_mj_packet'] <= r['v69_post_mj_packet'] for r in faulty))}
    for group, rr in (('all', rows), ('fault', faulty)):
        for arm in ARMS:
            for metric in METRICS:
                out[f'avg_{group}_{arm}_{metric}'] = avg(rr, f'{arm}_{metric}')
    out['rows'] = rows
    return out

def bootstrap(rows, seed, draws=2500):
    if not rows:
        return {}
    idx = np.random.default_rng(seed).integers(0, len(rows), size=(draws, len(rows)))
    out = {}
    for metric in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'longest_post_good_service_streak', 'first_three_low_service_round', 'sink_neighbor_alive_mean', 'mean_post_connected'):
        dif = np.asarray([r[f'v82_{metric}'] - r[f'v69_{metric}'] for r in rows], float)
        m = dif[idx].mean(axis=1)
        out[metric] = {'mean_v82_minus_v69': round(float(dif.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(m, 0.025)), 7), round(float(np.quantile(m, 0.975)), 7)]}
    return out

def select(v, g):
    ratio = lambda a, b: a / max(1e-12, b)
    checks = {'nontrivial_policy': v['true_policy_changes'] >= g['min_accepted_rounds'] and v['topologies_with_changes'] >= g['min_topologies_with_changes'], 'paired_service': v['fault_service_nondegrading_pairs'] >= g['min_fault_service_nondegrading_pairs'], 'paired_delivery': v['fault_delivery_nondegrading_pairs'] >= g['min_fault_delivery_nondegrading_pairs'], 'measured_service_gain': v['avg_fault_v82_post_service_rounds_75'] - v['avg_fault_v69_post_service_rounds_75'] >= g['min_mean_service_gain_rounds'], 'mean_delivery_ratio': ratio(v['avg_fault_v82_post_delivered'], v['avg_fault_v69_post_delivered']) >= g['min_mean_post_delivery_ratio'], 'energy_vs_v69': ratio(v['avg_fault_v82_post_mj_packet'], v['avg_fault_v69_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v69'], 'energy_vs_v81': ratio(v['avg_fault_v82_post_mj_packet'], v['avg_fault_v81_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v81'], 'connectivity': ratio(v['avg_fault_v82_mean_post_connected'], v['avg_fault_v69_mean_post_connected']) >= g['min_mean_connected_ratio'], 'sink_relay_survival': ratio(v['avg_fault_v82_sink_neighbor_alive_mean'], v['avg_fault_v69_sink_neighbor_alive_mean']) >= g['min_mean_sink_alive_ratio'], 'longest_streak': v['avg_fault_v82_longest_post_good_service_streak'] - v['avg_fault_v69_longest_post_good_service_streak'] >= g['min_mean_longest_streak_delta'], 'service_collapse_onset': v['avg_fault_v82_first_three_low_service_round'] - v['avg_fault_v69_first_three_low_service_round'] >= g['min_mean_first_three_low_delta']}
    ok = all(checks.values())
    return {'approved': ok, 'selected_policy': 'v82_service_stability' if ok else 'v69_reactive_fallback', 'checks': checks, 'stage': 'Frozen validation decision; holdout cannot revise', 'warning': 'Synthetic-only policy selection; not real-world certification'}

def _verify_calibration(folder):
    folder = Path(folder)
    lock = read(folder / 'calibration_manifest.json')
    required = ('protocol.json', 'model.json', 'calibration.json', 'calibration_risk.json', 'calibration_pairs.csv')
    if set(lock.get('sha256', {})) != set(required):
        raise ValueError('Incomplete V82 calibration seal')
    for n in required:
        if sha(folder / n) != lock['sha256'][n]:
            raise ValueError('Calibration changed: ' + n)
    validate_stability_risk(read(folder / 'calibration_risk.json'))
    p = read(folder / 'protocol.json')
    verify_v81_seal(SOURCE)
    if sha(SOURCE / 'calibration_risk.json') != p['v81_risk_sha256']:
        raise ValueError('Inherited V81 risk changed')
    return True

def verify_seal(folder):
    folder = Path(folder)
    lock = read(folder / 'seal_manifest.json')
    if lock.get('version') != 'V82' or set(lock.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V82 seal')
    for name in SEALED:
        if sha(folder / name) != lock['sha256'][name]:
            raise ValueError('V82 seal mismatch: ' + name)
    _verify_calibration(folder)
    return True

def freeze(folder):
    folder = Path(folder)
    if folder.exists():
        raise RuntimeError('Output exists; choose a fresh directory')
    verify_v81_seal(SOURCE)
    p = protocol()
    check_splits(p)
    p['v81_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    p['v81_risk_sha256'] = sha(SOURCE / 'calibration_risk.json')
    for name in ('model.json', 'calibration.json'):
        p['source_' + name + '_sha256'] = sha(SOURCE / name)
    folder.mkdir(parents=True)
    write(folder / 'protocol.json', p)
    for name in ('model.json', 'calibration.json'):
        shutil.copy2(SOURCE / name, folder / name)
    print('V82 FREEZE: pre-registered seeds, gates, config, inherited checkpoints', flush=True)

def calibrate(folder):
    folder = Path(folder)
    if (folder / 'calibration_manifest.json').exists() or (folder / 'validation.json').exists():
        raise RuntimeError('Calibration already exists or validation started')
    p = read(folder / 'protocol.json')
    check_splits(p)
    verify_v81_seal(SOURCE)
    if sha(SOURCE / 'calibration_risk.json') != p['v81_risk_sha256']:
        raise ValueError('V81 source risk changed')
    for name in ('model.json', 'calibration.json'):
        if sha(folder / name) != p['source_' + name + '_sha256']:
            raise ValueError('Checkpoint changed')
    rows = _risk_pairs(p['risk_calibration_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p)
    fitted = fit_stability(rows, p['risk_algorithm']['empirical_quantile_alpha'])
    write(folder / 'calibration_risk.json', fitted)
    with (folder / 'calibration_pairs.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    names = ('protocol.json', 'model.json', 'calibration.json', 'calibration_risk.json', 'calibration_pairs.csv')
    write(folder / 'calibration_manifest.json', {'sha256': {n: sha(folder / n) for n in names}})
    print('V82 CALIBRATION:', fitted, flush=True)

def validate(folder):
    folder = Path(folder)
    if (folder / 'validation.json').exists() or (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already exists')
    _verify_calibration(folder)
    p = read(folder / 'protocol.json')
    check_splits(p)
    v = compare(p['validation_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p, read(folder / 'calibration_risk.json'))
    v['fault_bootstrap'] = bootstrap([r for r in v['rows'] if r['fault_count'] > 0], 820080)
    write(folder / 'validation.json', v)
    write(folder / 'selection.json', select(v, p['gate']))
    write(folder / 'seal_manifest.json', {'version': 'V82', 'sha256': {n: sha(folder / n) for n in SEALED}})
    print('V82 VALIDATION:', {k: v[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V82 SELECTION:', read(folder / 'selection.json'), flush=True)

def holdout(folder):
    folder = Path(folder)
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already exists')
    verify_seal(folder)
    p = read(folder / 'protocol.json')
    check_splits(p)
    h = compare(p['holdout_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p, read(folder / 'calibration_risk.json'))
    h['fault_bootstrap'] = bootstrap([r for r in h['rows'] if r['fault_count'] > 0], 820081)
    choice = read(folder / 'selection.json')
    h['deployed_policy'] = choice['selected_policy']
    h['deployed_metrics_arm'] = 'v82' if choice['approved'] else 'v69'
    h['note'] = 'Holdout did not select or modify policy, risk or gate.'
    write(folder / 'holdout.json', h)
    for stage in ('validation', 'holdout'):
        rows = read(folder / (stage + '.json'))['rows']
        with (folder / (stage + '_pairs.csv')).open('w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print('V82 HOLDOUT:', {k: h[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V82 BOOTSTRAP:', h['fault_bootstrap'], flush=True)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--phase', choices=('all', 'freeze', 'calibration', 'validation', 'holdout'), default='all')
    p.add_argument('--out', type=Path, default=ROOT / 'outputs_v82')
    a = p.parse_args()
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
