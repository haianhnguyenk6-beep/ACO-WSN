"""V90 reproducible synthetic-topology benchmark; calibration->validation->holdout.

HOLDOUT IS NOT READ BEFORE MODEL SELECTION. No device reliability guarantees.
"""
from __future__ import annotations
import argparse, csv, statistics, shutil
from pathlib import Path
from dataclasses import asdict
import numpy as np
from v89_benchmark import verify_seal as verify_previous_seal
from v82_benchmark import sha, read, write, _wilson_upper
from v90_lifetime import LifetimeBalanceConfig
from v89_service_first import ServiceFirstConfig
from v90_simulator import simulate
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v89'
RISK_NAMES = tuple((f'source_v{n}_risk.json' for n in range(84, 90)))
CHECKPOINT = ('protocol.json', 'model.json', 'calibration.json') + RISK_NAMES
CALIB_FILES = CHECKPOINT + ('calibration_pairs.csv', 'calibration_risk.json')
SEALED = CALIB_FILES + ('calibration_manifest.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v89': 'v89_service_first_shadow', 'v90': 'v90_lifetime_shadow'}
METRICS = ('delivered', 'mj_packet', 'post_delivered', 'post_mj_packet', 'alive_end', 'connected_end', 'service_rounds_75', 'post_service_rounds_75', 'post_service_rounds_60', 'post_service_rounds_90', 'post_service_auc', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round', 'longest_good_service_streak', 'longest_post_good_service_streak')

def protocol():
    prev = read(SOURCE / 'protocol.json')
    hist = sorted(set(prev['historical_seeds'] + prev['development_seeds'] + prev['risk_calibration_seeds'] + prev['validation_seeds'] + prev['holdout_seeds']))
    return {'version': 'V90', 'title': 'Adaptive Service Recovery & Multi-Objective Network Lifetime Optimization', 'source': 'Frozen V89 model, calibration and V84-V89 risk coefficients; V90 bottleneck-aware candidate ranking', 'historical_seeds': hist, 'development_seeds': list(range(15700, 15708)), 'risk_calibration_seeds': list(range(15800, 15824)), 'validation_seeds': list(range(15900, 15924)), 'holdout_seeds': list(range(16000, 16024)), 'rounds': 44, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v90_cfg': asdict(LifetimeBalanceConfig()), 'evaluation_thresholds': [0.6, 0.75, 0.9], 'calibration_method': 'Independent topology-level synthetic harm Wilson upper bound; shrinks heuristic acceptance budget only', 'gate': {'min_accepted_rounds': 8, 'min_topologies_with_changes': 4, 'min_fault_service_nondegrading_pairs': 15, 'min_fault_delivery_nondegrading_pairs': 15, 'min_fault_multithreshold_nondegrading_pairs': 15, 'min_mean_service_gain_rounds': 0.1, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio_vs_v69': 1.0, 'max_mean_post_energy_ratio_vs_v89': 1.001, 'min_mean_service_auc_gain': 0.0, 'min_mean_60pct_gain': 0.0, 'min_mean_90pct_gain': 0.0, 'min_mean_connected_ratio': 0.995, 'min_mean_sink_alive_ratio': 0.995, 'min_mean_longest_streak_delta': 0.0, 'min_mean_first_three_low_delta': 0.0}, 'limitations': ['Synthetic simulation, not wireless hardware', 'Service horizons are surrogates trained from observed traffic', 'V69 fallback if any validation gate fails', 'Independent holdout after seal']}

def check_splits(p):
    seen = set(p['historical_seeds'])
    for k in ('development_seeds', 'risk_calibration_seeds', 'validation_seeds', 'holdout_seeds'):
        xs = p[k]
        if len(xs) != len(set(xs)) or any((x in seen for x in xs)):
            raise ValueError('Overlapping topology seeds in ' + k)
        seen.update(xs)
    return True

def risks(out):
    return [read(Path(out) / f'source_v{n}_risk.json') for n in range(84, 90)]

def simulate_arm(seed, traffic, fault, arm, m, c, p, rr, v90=None):
    config = LifetimeBalanceConfig(**p['v90_cfg']) if arm == 'v90_lifetime_shadow' else ServiceFirstConfig(**read(SOURCE / 'protocol.json')['v89_cfg']) if arm == 'v89_service_first_shadow' else None
    return simulate(seed, traffic, fault, arm, m, c, p['rounds'], config, conditional_calibration=rr[0] if config else None, candidate_calibration=rr[1] if config else None, service_gain_calibration=rr[2] if config else None, multihorizon_calibration=rr[3] if config else None, energy_service_calibration=rr[4] if config else None, service_first_calibration=rr[5] if config else None, lifetime_calibration=v90 if arm == 'v90_lifetime_shadow' else None)

def _scenario(i):
    return (STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)], FAULT_MODES[i % len(FAULT_MODES)])

def validate_risk(r):
    if not isinstance(r, dict) or r.get('version') != 'V90' or r.get('fault_topologies', 0) < 12:
        raise ValueError('Insufficient V90 calibration')
    if not 0.5 <= r.get('risk_scale', 0) <= 1.0 or not 0 <= r.get('wilson_upper', -1) <= 1.0:
        raise ValueError('Invalid V90 calibration scalar')
    return True

def fitted_risk(rows):
    fault = [r for r in rows if r['fault_count'] > 0]
    harms = sum((r['v90_post_delivered'] < r['v69_post_delivered'] or r['v90_post_service_rounds_75'] < r['v69_post_service_rounds_75'] or r['v90_post_service_auc'] < r['v69_post_service_auc'] for r in fault))
    upper = _wilson_upper(harms, len(fault))
    out = {'version': 'V90', 'calibration_topologies': len(rows), 'fault_topologies': len(fault), 'harm_topologies': harms, 'observed_harm_rate': round(harms / len(fault), 7), 'wilson_upper': round(upper, 7), 'risk_scale': round(max(0.55, 1.0 - 0.4 * upper), 7), 'method': 'Synthetic topology-level harm Wilson heuristic only', 'caveat': 'NOT an out-of-sample probability guarantee or hardware certification'}
    validate_risk(out)
    return out

def calibration_pairs(seeds, m, c, p, rr):
    rows = []
    for i, seed in enumerate(seeds):
        traffic, fault = _scenario(i)
        a = simulate_arm(seed, traffic, fault, 'v69_reactive', m, c, p, rr)
        b = simulate_arm(seed, traffic, fault, 'v90_lifetime_shadow', m, c, p, rr)
        assert [x['attempted'] for x in a['trace']] == [x['attempted'] for x in b['trace']]
        assert [(e['round'], e['failed_nodes']) for e in a['fault_events']] == [(e['round'], e['failed_nodes']) for e in b['fault_events']]
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': a['fault_count']}
        for name, x in (('v69', a), ('v90', b)):
            for k in ('post_delivered', 'post_service_rounds_75', 'post_service_auc', 'post_mj_packet'):
                row[name + '_' + k] = x[k]
        row['v90_accepted_rounds'] = b['accepted_rounds']
        rows.append(row)
    return rows

def compare(seeds, m, c, p, rr, r90):
    validate_risk(r90)
    rows = []
    for i, seed in enumerate(seeds):
        traffic, fault = _scenario(i)
        outs = {a: simulate_arm(seed, traffic, fault, arm, m, c, p, rr, r90) for a, arm in ARMS.items()}
        assert len({tuple((x['attempted'] for x in q['trace'])) for q in outs.values()}) == 1
        assert len({tuple(((e['round'], tuple(e['failed_nodes'])) for e in q['fault_events'])) for q in outs.values()}) == 1
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': outs['v69']['fault_count']}
        for name, x in outs.items():
            for k in METRICS:
                row[name + '_' + k] = x[k]
            for k in ('accepted_rounds', 'changed_parent_nodes'):
                row[name + '_' + k] = x[k]
        rows.append(row)
    fault = [r for r in rows if r['fault_count'] > 0]
    avg = lambda rs, k: round(statistics.mean((r[k] for r in rs)), 7) if rs else 0.0
    out = {'topologies': len(rows), 'fault_topologies': len(fault), 'no_fault_topologies': len(rows) - len(fault), 'true_policy_changes': sum((r['v90_accepted_rounds'] for r in rows)), 'topologies_with_changes': sum((r['v90_accepted_rounds'] > 0 for r in rows)), 'changed_parents_total': sum((r['v90_changed_parent_nodes'] for r in rows)), 'fault_service_nondegrading_pairs': sum((r['v90_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in fault)), 'fault_delivery_nondegrading_pairs': sum((r['v90_post_delivered'] >= r['v69_post_delivered'] for r in fault)), 'fault_multithreshold_nondegrading_pairs': sum((r['v90_post_service_auc'] >= r['v69_post_service_auc'] for r in fault))}
    for group, rs in (('all', rows), ('fault', fault)):
        for arm in ARMS:
            for metric in METRICS:
                out[f'avg_{group}_{arm}_{metric}'] = avg(rs, arm + '_' + metric)
    out['rows'] = rows
    return out

def bootstrap(rows, seed, draws=2000):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    index = rng.integers(0, len(rows), size=(draws, len(rows)))
    out = {}
    for metric in ('post_delivered', 'post_mj_packet', 'post_service_rounds_60', 'post_service_rounds_75', 'post_service_rounds_90', 'post_service_auc', 'longest_post_good_service_streak', 'first_three_low_service_round', 'sink_neighbor_alive_mean', 'mean_post_connected'):
        ds = np.array([r['v90_' + metric] - r['v69_' + metric] for r in rows], float)
        sample = ds[index].mean(axis=1)
        out[metric] = {'mean_v90_minus_v69': round(float(ds.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(sample, 0.025)), 7), round(float(np.quantile(sample, 0.975)), 7)]}
    return out

def select(v, g):
    ratio = lambda a, b: a / max(1e-12, b)
    difference = lambda metric: v['avg_fault_v90_' + metric] - v['avg_fault_v69_' + metric]
    checks = {'nontrivial': v['true_policy_changes'] >= g['min_accepted_rounds'] and v['topologies_with_changes'] >= g['min_topologies_with_changes'], 'paired_service': v['fault_service_nondegrading_pairs'] >= g['min_fault_service_nondegrading_pairs'], 'paired_delivery': v['fault_delivery_nondegrading_pairs'] >= g['min_fault_delivery_nondegrading_pairs'], 'paired_multithreshold': v['fault_multithreshold_nondegrading_pairs'] >= g['min_fault_multithreshold_nondegrading_pairs'], 'service_gain': difference('post_service_rounds_75') >= g['min_mean_service_gain_rounds'], 'delivery_ratio': ratio(v['avg_fault_v90_post_delivered'], v['avg_fault_v69_post_delivered']) >= g['min_mean_post_delivery_ratio'], 'energy_vs_v69': ratio(v['avg_fault_v90_post_mj_packet'], v['avg_fault_v69_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v69'], 'energy_vs_v89': ratio(v['avg_fault_v90_post_mj_packet'], v['avg_fault_v89_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v89'], 'multithreshold_auc': difference('post_service_auc') >= g['min_mean_service_auc_gain'], 'threshold_60': difference('post_service_rounds_60') >= g['min_mean_60pct_gain'], 'threshold_90': difference('post_service_rounds_90') >= g['min_mean_90pct_gain'], 'connectivity': ratio(v['avg_fault_v90_mean_post_connected'], v['avg_fault_v69_mean_post_connected']) >= g['min_mean_connected_ratio'], 'near_sink': ratio(v['avg_fault_v90_sink_neighbor_alive_mean'], v['avg_fault_v69_sink_neighbor_alive_mean']) >= g['min_mean_sink_alive_ratio'], 'streak': difference('longest_post_good_service_streak') >= g['min_mean_longest_streak_delta'], 'collapse_onset': difference('first_three_low_service_round') >= g['min_mean_first_three_low_delta']}
    ok = all(checks.values())
    return {'approved': ok, 'selected_policy': 'v90_lifetime' if ok else 'v69_reactive_fallback', 'checks': checks, 'stage': 'Locked before independent holdout', 'warning': 'Synthetic validation is not a wireless safety certificate'}

def _verify_checkpoint(out):
    out = Path(out)
    p = read(out / 'protocol.json')
    check_splits(p)
    verify_previous_seal(SOURCE)
    for name in CHECKPOINT[1:]:
        if sha(out / name) != p['frozen_sha256'][name]:
            raise ValueError('Frozen checkpoint tampered: ' + name)
    if sha(SOURCE / 'seal_manifest.json') != p['v89_seal_sha256']:
        raise ValueError('Prior seal tampered')
    return True

def _verify_calibration(out):
    out = Path(out)
    _verify_checkpoint(out)
    lock = read(out / 'calibration_manifest.json')
    if set(lock['sha256']) != set(CALIB_FILES):
        raise ValueError('Calibration manifest incomplete')
    for f in CALIB_FILES:
        if sha(out / f) != lock['sha256'][f]:
            raise ValueError('Calibration changed: ' + f)
    validate_risk(read(out / 'calibration_risk.json'))
    return True

def verify_seal(out):
    out = Path(out)
    lock = read(out / 'seal_manifest.json')
    if lock.get('version') != 'V90' or set(lock.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V90 seal')
    for f in SEALED:
        if sha(out / f) != lock['sha256'][f]:
            raise ValueError('Seal changed: ' + f)
    _verify_calibration(out)
    return True

def freeze(out):
    out = Path(out)
    if out.exists():
        raise RuntimeError('Output already exists; use a fresh folder')
    verify_previous_seal(SOURCE)
    p = protocol()
    check_splits(p)
    p['v89_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    out.mkdir(parents=True)
    p['frozen_sha256'] = {}
    mapping = {'model.json': 'model.json', 'calibration.json': 'calibration.json'}
    mapping.update({f'source_v{i}_risk.json': 'calibration_risk.json' if i == 89 else f'source_v{i}_risk.json' for i in range(84, 90)})
    for new, old in mapping.items():
        shutil.copy2(SOURCE / old, out / new)
        p['frozen_sha256'][new] = sha(out / new)
    write(out / 'protocol.json', p)
    print('V90 FROZEN protocol/splits/preregistered gate', flush=True)

def calibrate(out):
    out = Path(out)
    if (out / 'calibration_manifest.json').exists() or (out / 'validation.json').exists():
        raise RuntimeError('Calibration already locked')
    _verify_checkpoint(out)
    p = read(out / 'protocol.json')
    rows = calibration_pairs(p['risk_calibration_seeds'], read(out / 'model.json'), read(out / 'calibration.json'), p, risks(out))
    with (out / 'calibration_pairs.csv').open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    risk = fitted_risk(rows)
    write(out / 'calibration_risk.json', risk)
    write(out / 'calibration_manifest.json', {'version': 'V90', 'sha256': {f: sha(out / f) for f in CALIB_FILES}})
    print('V90 CALIBRATED', risk, flush=True)

def validate(out):
    out = Path(out)
    if (out / 'validation.json').exists() or (out / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already locked')
    _verify_calibration(out)
    p = read(out / 'protocol.json')
    v = compare(p['validation_seeds'], read(out / 'model.json'), read(out / 'calibration.json'), p, risks(out), read(out / 'calibration_risk.json'))
    v['fault_bootstrap'] = bootstrap([r for r in v['rows'] if r['fault_count'] > 0], 900080)
    write(out / 'validation.json', v)
    write(out / 'selection.json', select(v, p['gate']))
    write(out / 'seal_manifest.json', {'version': 'V90', 'sha256': {f: sha(out / f) for f in SEALED}})
    print('V90 VALIDATION', {k: v[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs', 'fault_multithreshold_nondegrading_pairs')}, flush=True)
    print('V90 SELECTION', read(out / 'selection.json'), flush=True)

def holdout(out):
    out = Path(out)
    if (out / 'holdout.json').exists():
        raise RuntimeError('Holdout already exists')
    verify_seal(out)
    p = read(out / 'protocol.json')
    h = compare(p['holdout_seeds'], read(out / 'model.json'), read(out / 'calibration.json'), p, risks(out), read(out / 'calibration_risk.json'))
    h['fault_bootstrap'] = bootstrap([r for r in h['rows'] if r['fault_count'] > 0], 900081)
    sel = read(out / 'selection.json')
    h['deployed_policy'] = sel['selected_policy']
    h['deployed_metrics_arm'] = 'v90' if sel['approved'] else 'v69'
    h['note'] = 'Selection locked before independent shadow holdout'
    write(out / 'holdout.json', h)
    for name in ('validation', 'holdout'):
        rows = read(out / (name + '.json'))['rows']
        with (out / (name + '_pairs.csv')).open('w', newline='', encoding='utf8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print('V90 HOLDOUT', {k: h[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs', 'fault_multithreshold_nondegrading_pairs')}, flush=True)
    print('V90 BOOTSTRAP', h['fault_bootstrap'], flush=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--phase', choices=('all', 'freeze', 'calibration', 'validation', 'holdout'), default='all')
    ap.add_argument('--out', type=Path, default=ROOT / 'outputs_v90')
    a = ap.parse_args()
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
