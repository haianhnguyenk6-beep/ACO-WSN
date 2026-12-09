"""V89 reproducible topology-level benchmark with sealed validation selection.

The predictive policy is evaluated entirely on synthetic topologies.
Holdout is NEVER read by calibration, validation or policy selection.
"""
from __future__ import annotations
import argparse, csv, statistics, shutil
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v88_benchmark import verify_seal as verify_previous_seal
from v82_benchmark import sha, read, write, _wilson_upper
from v86_service_gain import ServiceGainConfig
from v89_service_first import ServiceFirstConfig
from v88_energy_service import EnergyServiceConfig
from v87_multihorizon import MultiHorizonConfig
from v89_simulator import simulate
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
from v84_conditional import validate_conditional_calibration
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v88'
CHECKPOINT = ('protocol.json', 'model.json', 'calibration.json', 'source_v84_risk.json', 'source_v85_risk.json', 'source_v86_risk.json', 'source_v87_risk.json', 'source_v88_risk.json')
CALIB_FILES = CHECKPOINT + ('calibration_pairs.csv', 'calibration_risk.json')
SEALED = CALIB_FILES + ('calibration_manifest.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v88': 'v88_energy_service_shadow', 'v89': 'v89_service_first_shadow'}
METRICS = ('delivered', 'mj_packet', 'post_delivered', 'post_mj_packet', 'alive_end', 'connected_end', 'service_rounds_75', 'post_service_rounds_75', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round', 'longest_good_service_streak', 'longest_post_good_service_streak')

def protocol():
    prev = read(SOURCE / 'protocol.json')
    hist = sorted(set(prev['historical_seeds'] + prev['development_seeds'] + prev['risk_calibration_seeds'] + prev['validation_seeds'] + prev['holdout_seeds']))
    return {'version': 'V89', 'title': 'Service-First Pareto ACO & Energy-Efficient Fault Recovery', 'source': 'Frozen V88 checkpoint, model, V84–V88 risks; V89 service-first Pareto generator', 'historical_seeds': hist, 'development_seeds': list(range(15300, 15308)), 'risk_calibration_seeds': list(range(15400, 15424)), 'validation_seeds': list(range(15500, 15524)), 'holdout_seeds': list(range(15600, 15624)), 'rounds': 44, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v89_cfg': asdict(ServiceFirstConfig()), 'calibration_method': 'Independent synthetic-topology joint delivery/service harm Wilson upper bound, risk budget shrinkage only', 'gate': {'min_accepted_rounds': 8, 'min_topologies_with_changes': 4, 'min_fault_service_nondegrading_pairs': 15, 'min_fault_delivery_nondegrading_pairs': 15, 'min_mean_service_gain_rounds': 0.1, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio_vs_v69': 1.0, 'max_mean_post_energy_ratio_vs_v88': 1.001, 'min_mean_connected_ratio': 0.995, 'min_mean_sink_alive_ratio': 0.995, 'min_mean_longest_streak_delta': 0.0, 'min_mean_first_three_low_delta': 0.0}, 'limitations': ['Predictions use a deterministic proxy built from observed traffic', 'Not a radio/device test or physical safety guarantee', 'V69 fallback if any validation gate fails', 'Holdout only after sealed validation policy selection']}

def check_splits(p):
    seen = set(p['historical_seeds'])
    for key in ('development_seeds', 'risk_calibration_seeds', 'validation_seeds', 'holdout_seeds'):
        values = p[key]
        if len(set(values)) != len(values) or any((v in seen for v in values)):
            raise ValueError('Seed collision: ' + key)
        seen.update(values)
    return True

def validate_risk(r):
    if not isinstance(r, dict) or r.get('version') != 'V89' or r.get('fault_topologies', 0) < 12:
        raise ValueError('Insufficient V89 independent calibration')
    if not (0.5 <= r.get('risk_scale', 0) <= 1.0 and 0 <= r.get('wilson_upper', -1) <= 1):
        raise ValueError('Invalid V89 calibration')
    return True

def fitted_risk(rows):
    fault = [r for r in rows if r['fault_count'] > 0]
    if len(fault) < 12:
        raise ValueError('Too few faulty topology calibration cases')
    harms = sum((r['v89_post_delivered'] < r['v69_post_delivered'] or r['v89_post_service_rounds_75'] < r['v69_post_service_rounds_75'] for r in fault))
    upper = _wilson_upper(harms, len(fault))
    r = {'version': 'V89', 'calibration_topologies': len(rows), 'fault_topologies': len(fault), 'harm_topologies': harms, 'observed_harm_rate': round(harms / len(fault), 7), 'wilson_upper': round(upper, 7), 'risk_scale': round(max(0.55, 1.0 - 0.4 * upper), 7), 'method': 'Synthetic topology-level Wilson bound used for heuristic risk budget only', 'caveat': 'Does not provide a conditional safety guarantee in real hardware'}
    validate_risk(r)
    return r

def _scenario(i):
    return (STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)], FAULT_MODES[i % len(FAULT_MODES)])

def calibration_pairs(seeds, m, c, p, r84, r85, r86, r87, r88):
    rows = []
    for idx, seed in enumerate(seeds):
        traffic, fault = _scenario(idx)
        b = simulate(seed, traffic, fault, 'v69_reactive', m, c, p['rounds'])
        q = simulate(seed, traffic, fault, 'v89_service_first_shadow', m, c, p['rounds'], ServiceFirstConfig(**p['v89_cfg']), conditional_calibration=r84, candidate_calibration=r85, service_gain_calibration=r86, multihorizon_calibration=r87, energy_service_calibration=r88)
        assert [x['attempted'] for x in b['trace']] == [x['attempted'] for x in q['trace']]
        assert [(e['round'], e['failed_nodes']) for e in b['fault_events']] == [(e['round'], e['failed_nodes']) for e in q['fault_events']]
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': b['fault_count']}
        for name, x in (('v69', b), ('v89', q)):
            for met in ('post_delivered', 'post_service_rounds_75', 'post_mj_packet'):
                row[name + '_' + met] = x[met]
        row['v89_accepted_rounds'] = q['accepted_rounds']
        rows.append(row)
    return rows

def compare(seeds, m, c, p, r84, r85, r86, r87, r88, r89):
    validate_conditional_calibration(r84)
    validate_risk(r89)
    rows = []
    for idx, seed in enumerate(seeds):
        traffic, fault = _scenario(idx)
        outs = {}
        for label, arm in ARMS.items():
            cfg = ServiceFirstConfig(**p['v89_cfg']) if label == 'v89' else EnergyServiceConfig(**read(SOURCE / 'protocol.json')['v88_cfg']) if label == 'v88' else None
            outs[label] = simulate(seed, traffic, fault, arm, m, c, p['rounds'], cfg, conditional_calibration=r84 if label != 'v69' else None, candidate_calibration=r85 if label != 'v69' else None, service_gain_calibration=r86 if label != 'v69' else None, multihorizon_calibration=r87 if label != 'v69' else None, energy_service_calibration=r88 if label != 'v69' else None, service_first_calibration=r89 if label == 'v89' else None)
        b = outs['v69']
        assert len({tuple((x['attempted'] for x in q['trace'])) for q in outs.values()}) == 1
        assert all(([(e['round'], e['failed_nodes']) for e in x['fault_events']] == [(e['round'], e['failed_nodes']) for e in b['fault_events']] for x in outs.values()))
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': b['fault_count']}
        for name, x in outs.items():
            for met in METRICS:
                row[name + '_' + met] = x[met]
            for met in ('accepted_rounds', 'changed_parent_nodes'):
                row[name + '_' + met] = x[met]
        rows.append(row)
    fault = [r for r in rows if r['fault_count'] > 0]
    avg = lambda rr, k: round(statistics.mean((r[k] for r in rr)), 7) if rr else 0.0
    out = {'topologies': len(rows), 'fault_topologies': len(fault), 'no_fault_topologies': len(rows) - len(fault), 'true_policy_changes': sum((r['v89_accepted_rounds'] for r in rows)), 'topologies_with_changes': sum((r['v89_accepted_rounds'] > 0 for r in rows)), 'changed_parents_total': sum((r['v89_changed_parent_nodes'] for r in rows)), 'fault_service_nondegrading_pairs': sum((r['v89_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in fault)), 'fault_delivery_nondegrading_pairs': sum((r['v89_post_delivered'] >= r['v69_post_delivered'] for r in fault))}
    for group, rr in (('all', rows), ('fault', fault)):
        for label in ARMS:
            for met in METRICS:
                out[f'avg_{group}_{label}_{met}'] = avg(rr, label + '_' + met)
    out['rows'] = rows
    return out

def bootstrap(rows, seed, draws=2000):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(rows), size=(draws, len(rows)))
    out = {}
    for met in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'longest_post_good_service_streak', 'first_three_low_service_round', 'sink_neighbor_alive_mean', 'mean_post_connected'):
        delta = np.array([r['v89_' + met] - r['v69_' + met] for r in rows], float)
        means = delta[idx].mean(axis=1)
        out[met] = {'mean_v89_minus_v69': round(float(delta.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(means, 0.025)), 7), round(float(np.quantile(means, 0.975)), 7)]}
    return out

def select(v, g):
    ratio = lambda a, b: a / max(1e-12, b)
    checks = {'nontrivial': v['true_policy_changes'] >= g['min_accepted_rounds'] and v['topologies_with_changes'] >= g['min_topologies_with_changes'], 'paired_service': v['fault_service_nondegrading_pairs'] >= g['min_fault_service_nondegrading_pairs'], 'paired_delivery': v['fault_delivery_nondegrading_pairs'] >= g['min_fault_delivery_nondegrading_pairs'], 'service_gain': v['avg_fault_v89_post_service_rounds_75'] - v['avg_fault_v69_post_service_rounds_75'] >= g['min_mean_service_gain_rounds'], 'delivery_ratio': ratio(v['avg_fault_v89_post_delivered'], v['avg_fault_v69_post_delivered']) >= g['min_mean_post_delivery_ratio'], 'energy_vs_v69': ratio(v['avg_fault_v89_post_mj_packet'], v['avg_fault_v69_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v69'], 'energy_vs_v88': ratio(v['avg_fault_v89_post_mj_packet'], v['avg_fault_v88_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v88'], 'connectivity': ratio(v['avg_fault_v89_mean_post_connected'], v['avg_fault_v69_mean_post_connected']) >= g['min_mean_connected_ratio'], 'near_sink': ratio(v['avg_fault_v89_sink_neighbor_alive_mean'], v['avg_fault_v69_sink_neighbor_alive_mean']) >= g['min_mean_sink_alive_ratio'], 'streak': v['avg_fault_v89_longest_post_good_service_streak'] - v['avg_fault_v69_longest_post_good_service_streak'] >= g['min_mean_longest_streak_delta'], 'collapse_onset': v['avg_fault_v89_first_three_low_service_round'] - v['avg_fault_v69_first_three_low_service_round'] >= g['min_mean_first_three_low_delta']}
    passed = all(checks.values())
    return {'approved': passed, 'selected_policy': 'v89_service_first' if passed else 'v69_reactive_fallback', 'checks': checks, 'stage': 'Locked before independent holdout', 'warning': 'Validation gate is not hardware safety certification'}

def _verify_checkpoint(out):
    out = Path(out)
    p = read(out / 'protocol.json')
    check_splits(p)
    verify_previous_seal(SOURCE)
    for name in CHECKPOINT[1:]:
        if sha(out / name) != p['frozen_sha256'][name]:
            raise ValueError('Frozen source changed: ' + name)
    if sha(SOURCE / 'seal_manifest.json') != p['v88_seal_sha256']:
        raise ValueError('Previous seal changed')
    return True

def _verify_calibration(out):
    out = Path(out)
    _verify_checkpoint(out)
    lock = read(out / 'calibration_manifest.json')
    if set(lock.get('sha256', {})) != set(CALIB_FILES):
        raise ValueError('Incomplete V89 calibration lock')
    for name in CALIB_FILES:
        if sha(out / name) != lock['sha256'][name]:
            raise ValueError('Calibration changed: ' + name)
    validate_risk(read(out / 'calibration_risk.json'))
    return True

def verify_seal(out):
    out = Path(out)
    lock = read(out / 'seal_manifest.json')
    if lock.get('version') != 'V89' or set(lock.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V89 seal')
    for name in SEALED:
        if sha(out / name) != lock['sha256'][name]:
            raise ValueError('V89 seal mismatch: ' + name)
    _verify_calibration(out)
    return True

def freeze(out):
    out = Path(out)
    if out.exists():
        raise RuntimeError('Output exists; use fresh directory')
    verify_previous_seal(SOURCE)
    p = protocol()
    check_splits(p)
    p['v88_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    out.mkdir(parents=True)
    p['frozen_sha256'] = {}
    mapping = {'model.json': 'model.json', 'calibration.json': 'calibration.json', 'source_v84_risk.json': 'source_v84_risk.json', 'source_v85_risk.json': 'source_v85_risk.json', 'source_v86_risk.json': 'source_v86_risk.json', 'source_v87_risk.json': 'source_v87_risk.json', 'source_v88_risk.json': 'calibration_risk.json'}
    for new, old in mapping.items():
        shutil.copy2(SOURCE / old, out / new)
        p['frozen_sha256'][new] = sha(out / new)
    write(out / 'protocol.json', p)
    print('V89 FROZEN: splits, V88 checkpoint, preregistered gate', flush=True)

def calibrate(out):
    out = Path(out)
    if (out / 'calibration_manifest.json').exists() or (out / 'validation.json').exists():
        raise RuntimeError('Calibration already locked')
    _verify_checkpoint(out)
    p = read(out / 'protocol.json')
    rows = calibration_pairs(p['risk_calibration_seeds'], read(out / 'model.json'), read(out / 'calibration.json'), p, read(out / 'source_v84_risk.json'), read(out / 'source_v85_risk.json'), read(out / 'source_v86_risk.json'), read(out / 'source_v87_risk.json'), read(out / 'source_v88_risk.json'))
    with (out / 'calibration_pairs.csv').open('w', newline='', encoding='utf8') as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    risk = fitted_risk(rows)
    write(out / 'calibration_risk.json', risk)
    write(out / 'calibration_manifest.json', {'version': 'V89', 'sha256': {n: sha(out / n) for n in CALIB_FILES}})
    print('V89 CALIBRATION', risk, flush=True)

def validate(out):
    out = Path(out)
    if (out / 'validation.json').exists() or (out / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already locked')
    _verify_calibration(out)
    p = read(out / 'protocol.json')
    v = compare(p['validation_seeds'], read(out / 'model.json'), read(out / 'calibration.json'), p, read(out / 'source_v84_risk.json'), read(out / 'source_v85_risk.json'), read(out / 'source_v86_risk.json'), read(out / 'source_v87_risk.json'), read(out / 'source_v88_risk.json'), read(out / 'calibration_risk.json'))
    v['fault_bootstrap'] = bootstrap([r for r in v['rows'] if r['fault_count'] > 0], 890080)
    write(out / 'validation.json', v)
    write(out / 'selection.json', select(v, p['gate']))
    write(out / 'seal_manifest.json', {'version': 'V89', 'sha256': {n: sha(out / n) for n in SEALED}})
    print('V89 VALIDATION', {k: v[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V89 SELECTION', read(out / 'selection.json'), flush=True)

def holdout(out):
    out = Path(out)
    if (out / 'holdout.json').exists():
        raise RuntimeError('Holdout already exists')
    verify_seal(out)
    p = read(out / 'protocol.json')
    ho = compare(p['holdout_seeds'], read(out / 'model.json'), read(out / 'calibration.json'), p, read(out / 'source_v84_risk.json'), read(out / 'source_v85_risk.json'), read(out / 'source_v86_risk.json'), read(out / 'source_v87_risk.json'), read(out / 'source_v88_risk.json'), read(out / 'calibration_risk.json'))
    ho['fault_bootstrap'] = bootstrap([r for r in ho['rows'] if r['fault_count'] > 0], 890081)
    s = read(out / 'selection.json')
    ho['deployed_policy'] = s['selected_policy']
    ho['deployed_metrics_arm'] = 'v89' if s['approved'] else 'v69'
    ho['note'] = 'Selection is fixed before independent shadow holdout'
    write(out / 'holdout.json', ho)
    for stage in ('validation', 'holdout'):
        rows = read(out / (stage + '.json'))['rows']
        with (out / (stage + '_pairs.csv')).open('w', newline='', encoding='utf8') as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)
    print('V89 HOLDOUT', {k: ho[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V89 BOOTSTRAP', ho['fault_bootstrap'], flush=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--phase', choices=('all', 'freeze', 'calibration', 'validation', 'holdout'), default='all')
    ap.add_argument('--out', type=Path, default=ROOT / 'outputs_v89')
    a = ap.parse_args()
    if a.phase in ('freeze', 'all'):
        freeze(a.out)
    if a.phase in ('calibration', 'all'):
        calibrate(a.out)
    if a.phase in ('validation', 'all'):
        validate(a.out)
    if a.phase in ('holdout', 'all'):
        holdout(a.out)
if __name__ == '__main__':
    main()
