"""V85 preregistered synthetic experiment: calibration -> validation/seal -> blind holdout.

All seeds and thresholds must be committed before validation, and selection is
sealed before holdout. Physical topology, not fault schedule, is independent.
"""
from __future__ import annotations
import argparse, csv, json, shutil, statistics
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v84_benchmark import verify_seal as verify_previous_seal, protocol as previous_protocol
from v82_benchmark import sha, read, write, _wilson_upper
from v85_generator import CandidateConfig, context_candidates, context_of
from v85_simulator import simulate
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
from v84_conditional import validate_conditional_calibration
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v84'
SEALED = ('protocol.json', 'model.json', 'calibration.json', 'source_v84_risk.json', 'calibration_pairs.csv', 'calibration_risk.json', 'calibration_manifest.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v84': 'v84_conditional_shadow', 'v85': 'v85_context_aco_shadow'}
METRICS = ('delivered', 'mj_packet', 'post_delivered', 'post_mj_packet', 'alive_end', 'connected_end', 'service_rounds_75', 'post_service_rounds_75', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round', 'longest_good_service_streak', 'longest_post_good_service_streak')

def protocol():
    prev = previous_protocol()
    history = sorted(set(prev['historical_seeds'] + prev['development_seeds'] + prev['risk_calibration_seeds'] + prev['validation_seeds'] + prev['holdout_seeds']))
    return {'version': 'V85', 'title': 'Context-Aware Candidate Generation & Service-Gain Optimization', 'source': 'V84 sealed checkpoint; V85 independent candidate generator', 'historical_seeds': history, 'development_seeds': list(range(13900, 13908)), 'risk_calibration_seeds': list(range(13950, 13998)), 'validation_seeds': list(range(14000, 14024)), 'holdout_seeds': list(range(14100, 14124)), 'rounds': 44, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v85_cfg': asdict(CandidateConfig()), 'risk_algorithm': {'confidence': 0.8, 'policy': 'V85 uncalibrated on independent synthetic topologies', 'formula': 'risk_scale = max(0.55, 1 - 0.35 * Wilson_upper(harm_rate))', 'warning': 'heuristic shrinkage, not statistical route-conditional safety guarantee'}, 'gate': {'min_topologies_with_changes': 4, 'min_accepted_rounds': 8, 'min_fault_service_nondegrading_pairs': 15, 'min_fault_delivery_nondegrading_pairs': 15, 'min_mean_service_gain_rounds': 0.1, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio_vs_v69': 1.003, 'max_mean_post_energy_ratio_vs_v84': 1.003, 'min_mean_connected_ratio': 0.995, 'min_mean_sink_alive_ratio': 0.995, 'min_mean_longest_streak_delta': 0.0, 'min_mean_first_three_low_delta': 0.0}, 'limitations': ['Not measured on real WSN hardware', 'Routing may fall back to V69', 'Service envelope is a deterministic synthetic approximation', 'No holdout-dependent threshold tuning']}

def check_splits(p):
    seen = set(p['historical_seeds'])
    for key in ('development_seeds', 'risk_calibration_seeds', 'validation_seeds', 'holdout_seeds'):
        v = p[key]
        if len(v) != len(set(v)) or any((x in seen for x in v)):
            raise ValueError('Seed collision: ' + key)
        seen.update(v)
    return True

def validate_candidate_risk(risk):
    if not isinstance(risk, dict) or risk.get('version') != 'V85' or risk.get('n_fault_topologies', 0) < 10:
        raise ValueError('Independent V85 calibration is required')
    if not 0.5 <= risk.get('risk_scale', 0) <= 1.0 or not 0 <= risk.get('wilson_upper', -1) <= 1:
        raise ValueError('Invalid V85 risk calibration')
    return True

def fitted_risk(rows):
    fault = [r for r in rows if r['fault_count'] > 0]
    if len(fault) < 10:
        raise ValueError('Too few calibration fault topologies')
    harm = sum((r['v85_post_delivered'] < r['v69_post_delivered'] or r['v85_post_service_rounds_75'] < r['v69_post_service_rounds_75'] for r in fault))
    upper = _wilson_upper(harm, len(fault))
    risk = {'version': 'V85', 'n_calibration_topologies': len(rows), 'n_fault_topologies': len(fault), 'harm_topologies': harm, 'observed_harm_rate': round(harm / len(fault), 7), 'wilson_upper': round(upper, 7), 'risk_scale': round(max(0.55, 1.0 - 0.35 * upper), 7), 'method': 'Wilson upper bound modulates heuristic context-dependent risk caps', 'caveat': 'Not a per-candidate probability or a physical reliability certificate'}
    validate_candidate_risk(risk)
    return risk

def calibration_pairs(seeds, model, calibration, p, source_risk):
    rows = []
    for idx, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[idx % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[idx % len(FAULT_MODES)]
        b = simulate(seed, traffic, fault, 'v69_reactive', model, calibration, p['rounds'])
        x = simulate(seed, traffic, fault, 'v85_context_aco_shadow', model, calibration, p['rounds'], CandidateConfig(**p['v85_cfg']), conditional_calibration=source_risk)
        if [z['attempted'] for z in b['trace']] != [z['attempted'] for z in x['trace']]:
            raise AssertionError('Traffic mismatch')
        if b['fault_events'] != x['fault_events'] and [e['failed_nodes'] for e in b['fault_events']] != [e['failed_nodes'] for e in x['fault_events']]:
            raise AssertionError('Fault mismatch')
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': b['fault_count']}
        for arm, r in (('v69', b), ('v85', x)):
            for metric in ('post_delivered', 'post_service_rounds_75', 'post_mj_packet'):
                row[arm + '_' + metric] = r[metric]
        row['v85_accepted_rounds'] = x['accepted_rounds']
        rows.append(row)
    return rows

def compare(seeds, model, calibration, p, source_risk, risk):
    validate_conditional_calibration(source_risk)
    validate_candidate_risk(risk)
    rows = []
    r81 = read(ROOT / 'outputs_v81/calibration_risk.json')
    r82 = read(ROOT / 'outputs_v82/calibration_risk.json')
    r83 = read(ROOT / 'outputs_v83/calibration_risk.json')
    for idx, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[idx % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[idx % len(FAULT_MODES)]
        outcomes = {}
        for label, arm in ARMS.items():
            from v84_conditional import ConditionalConfig
            cfg = CandidateConfig(**p['v85_cfg']) if label == 'v85' else ConditionalConfig(**read(SOURCE / 'protocol.json')['v84_cfg']) if label == 'v84' else None
            outcomes[label] = simulate(seed, traffic, fault, arm, model, calibration, p['rounds'], cfg, risk_calibration=r81 if label == 'v84' else None, stability_calibration=r82 if label == 'v84' else None, reliability_calibration=r83 if label == 'v84' else None, conditional_calibration=source_risk if label != 'v69' else None, candidate_calibration=risk if label == 'v85' else None)
        b = outcomes['v69']
        if len({tuple((z['attempted'] for z in x['trace'])) for x in outcomes.values()}) != 1:
            raise AssertionError('Traffic mismatch')
        if any(([(e['round'], e['failed_nodes']) for e in x['fault_events']] != [(e['round'], e['failed_nodes']) for e in b['fault_events']] for x in outcomes.values())):
            raise AssertionError('Fault mismatch')
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': b['fault_count']}
        for arm, x in outcomes.items():
            for metric in METRICS:
                row[arm + '_' + metric] = x[metric]
            for field in ('accepted_rounds', 'changed_parent_nodes'):
                row[arm + '_' + field] = x[field]
        rows.append(row)
    faulty = [r for r in rows if r['fault_count'] > 0]
    avg = lambda rr, k: round(statistics.mean((r[k] for r in rr)), 7) if rr else 0.0
    out = {'topologies': len(rows), 'fault_topologies': len(faulty), 'no_fault_topologies': len(rows) - len(faulty), 'true_policy_changes': sum((r['v85_accepted_rounds'] for r in rows)), 'topologies_with_changes': sum((r['v85_accepted_rounds'] > 0 for r in rows)), 'changed_parents_total': sum((r['v85_changed_parent_nodes'] for r in rows)), 'fault_service_nondegrading_pairs': sum((r['v85_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in faulty)), 'fault_delivery_nondegrading_pairs': sum((r['v85_post_delivered'] >= r['v69_post_delivered'] for r in faulty))}
    for group, rr in (('all', rows), ('fault', faulty)):
        for label in ARMS:
            for metric in METRICS:
                out[f'avg_{group}_{label}_{metric}'] = avg(rr, label + '_' + metric)
    out['rows'] = rows
    return out

def bootstrap(rows, seed, draws=2500):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(rows), size=(draws, len(rows)))
    out = {}
    for metric in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'longest_post_good_service_streak', 'first_three_low_service_round', 'sink_neighbor_alive_mean', 'mean_post_connected'):
        delta = np.array([r['v85_' + metric] - r['v69_' + metric] for r in rows], float)
        means = delta[idx].mean(axis=1)
        out[metric] = {'mean_v85_minus_v69': round(float(delta.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(means, 0.025)), 7), round(float(np.quantile(means, 0.975)), 7)]}
    return out

def select(v, g):
    ratio = lambda a, b: a / max(1e-12, b)
    checks = {'nontrivial_policy': v['true_policy_changes'] >= g['min_accepted_rounds'] and v['topologies_with_changes'] >= g['min_topologies_with_changes'], 'paired_service': v['fault_service_nondegrading_pairs'] >= g['min_fault_service_nondegrading_pairs'], 'paired_delivery': v['fault_delivery_nondegrading_pairs'] >= g['min_fault_delivery_nondegrading_pairs'], 'measured_service_gain': v['avg_fault_v85_post_service_rounds_75'] - v['avg_fault_v69_post_service_rounds_75'] >= g['min_mean_service_gain_rounds'], 'mean_delivery_ratio': ratio(v['avg_fault_v85_post_delivered'], v['avg_fault_v69_post_delivered']) >= g['min_mean_post_delivery_ratio'], 'energy_vs_v69': ratio(v['avg_fault_v85_post_mj_packet'], v['avg_fault_v69_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v69'], 'energy_vs_v84': ratio(v['avg_fault_v85_post_mj_packet'], v['avg_fault_v84_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v84'], 'connectivity': ratio(v['avg_fault_v85_mean_post_connected'], v['avg_fault_v69_mean_post_connected']) >= g['min_mean_connected_ratio'], 'sink_relay_survival': ratio(v['avg_fault_v85_sink_neighbor_alive_mean'], v['avg_fault_v69_sink_neighbor_alive_mean']) >= g['min_mean_sink_alive_ratio'], 'longest_streak': v['avg_fault_v85_longest_post_good_service_streak'] - v['avg_fault_v69_longest_post_good_service_streak'] >= g['min_mean_longest_streak_delta'], 'service_collapse_onset': v['avg_fault_v85_first_three_low_service_round'] - v['avg_fault_v69_first_three_low_service_round'] >= g['min_mean_first_three_low_delta']}
    return {'approved': all(checks.values()), 'selected_policy': 'v85_context_aco' if all(checks.values()) else 'v69_reactive_fallback', 'checks': checks, 'stage': 'Frozen before first holdout read', 'warning': 'Synthetic-only policy gate, not WSN reliability certification'}

def _verify_calibration(folder):
    folder = Path(folder)
    lock = read(folder / 'calibration_manifest.json')
    expected = ('protocol.json', 'model.json', 'calibration.json', 'source_v84_risk.json', 'calibration_risk.json', 'calibration_pairs.csv')
    if set(lock.get('sha256', {})) != set(expected):
        raise ValueError('Incomplete V85 calibration manifest')
    for n in expected:
        if sha(folder / n) != lock['sha256'][n]:
            raise ValueError('Calibration changed: ' + n)
    verify_previous_seal(SOURCE)
    p = read(folder / 'protocol.json')
    check_splits(p)
    for n in ('model.json', 'calibration.json'):
        if p['source_' + n + '_sha256'] != sha(SOURCE / n):
            raise ValueError('Frozen source changed: ' + n)
    if p['v84_seal_sha256'] != sha(SOURCE / 'seal_manifest.json') or p['v84_risk_sha256'] != sha(SOURCE / 'calibration_risk.json') or p['v84_risk_sha256'] != sha(folder / 'source_v84_risk.json'):
        raise ValueError('Frozen V84 seal changed')
    validate_candidate_risk(read(folder / 'calibration_risk.json'))
    return True

def verify_seal(folder):
    folder = Path(folder)
    lock = read(folder / 'seal_manifest.json')
    if lock.get('version') != 'V85' or set(lock.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V85 seal')
    for n in SEALED:
        if sha(folder / n) != lock['sha256'][n]:
            raise ValueError('V85 seal mismatch: ' + n)
    _verify_calibration(folder)
    return True

def freeze(folder):
    folder = Path(folder)
    if folder.exists():
        raise RuntimeError('Output exists; choose new directory')
    verify_previous_seal(SOURCE)
    p = protocol()
    check_splits(p)
    p['v84_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    p['v84_risk_sha256'] = sha(SOURCE / 'calibration_risk.json')
    for n in ('model.json', 'calibration.json'):
        p['source_' + n + '_sha256'] = sha(SOURCE / n)
    folder.mkdir(parents=True)
    write(folder / 'protocol.json', p)
    for n in ('model.json', 'calibration.json'):
        shutil.copy2(SOURCE / n, folder / n)
    shutil.copy2(SOURCE / 'calibration_risk.json', folder / 'source_v84_risk.json')
    print('V85 FREEZE: V84 checkpoint and independent topology splits fixed', flush=True)

def calibrate(folder):
    folder = Path(folder)
    if (folder / 'calibration_manifest.json').exists() or (folder / 'validation.json').exists():
        raise RuntimeError('Calibration already exists')
    p = read(folder / 'protocol.json')
    check_splits(p)
    verify_previous_seal(SOURCE)
    for n in ('model.json', 'calibration.json'):
        if sha(folder / n) != p['source_' + n + '_sha256']:
            raise ValueError('Frozen model changed')
    if sha(folder / 'source_v84_risk.json') != p['v84_risk_sha256']:
        raise ValueError('Inherited V84 risk changed')
    source_risk = read(folder / 'source_v84_risk.json')
    validate_conditional_calibration(source_risk)
    rows = calibration_pairs(p['risk_calibration_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p, source_risk)
    risk = fitted_risk(rows)
    with (folder / 'calibration_pairs.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write(folder / 'calibration_risk.json', risk)
    names = ('protocol.json', 'model.json', 'calibration.json', 'source_v84_risk.json', 'calibration_risk.json', 'calibration_pairs.csv')
    write(folder / 'calibration_manifest.json', {'sha256': {n: sha(folder / n) for n in names}})
    print('V85 CALIBRATION:', risk, flush=True)

def validate(folder):
    folder = Path(folder)
    if (folder / 'validation.json').exists() or (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already exists')
    _verify_calibration(folder)
    p = read(folder / 'protocol.json')
    check_splits(p)
    val = compare(p['validation_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p, read(folder / 'source_v84_risk.json'), read(folder / 'calibration_risk.json'))
    val['fault_bootstrap'] = bootstrap([r for r in val['rows'] if r['fault_count'] > 0], 850080)
    write(folder / 'validation.json', val)
    write(folder / 'selection.json', select(val, p['gate']))
    write(folder / 'seal_manifest.json', {'version': 'V85', 'sha256': {n: sha(folder / n) for n in SEALED}})
    print('V85 VALIDATION:', {k: val[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V85 SELECTION:', read(folder / 'selection.json'), flush=True)

def holdout(folder):
    folder = Path(folder)
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already exists')
    verify_seal(folder)
    p = read(folder / 'protocol.json')
    check_splits(p)
    ho = compare(p['holdout_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p, read(folder / 'source_v84_risk.json'), read(folder / 'calibration_risk.json'))
    ho['fault_bootstrap'] = bootstrap([r for r in ho['rows'] if r['fault_count'] > 0], 850081)
    choice = read(folder / 'selection.json')
    ho['deployed_policy'] = choice['selected_policy']
    ho['deployed_metrics_arm'] = 'v85' if choice['approved'] else 'v69'
    ho['note'] = 'Selection frozen before holdout; shadow observations cannot change eligibility.'
    write(folder / 'holdout.json', ho)
    for split in ('validation', 'holdout'):
        rows = read(folder / (split + '.json'))['rows']
        with (folder / (split + '_pairs.csv')).open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print('V85 HOLDOUT:', {k: ho[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V85 BOOTSTRAP:', ho['fault_bootstrap'], flush=True)

def main():
    a = argparse.ArgumentParser()
    a.add_argument('--phase', choices=('all', 'freeze', 'calibration', 'validation', 'holdout'), default='all')
    a.add_argument('--out', type=Path, default=ROOT / 'outputs_v85')
    opts = a.parse_args()
    if opts.phase in ('all', 'freeze'):
        freeze(opts.out)
    if opts.phase in ('all', 'calibration'):
        calibrate(opts.out)
    if opts.phase in ('all', 'validation'):
        validate(opts.out)
    if opts.phase in ('all', 'holdout'):
        holdout(opts.out)
if __name__ == '__main__':
    main()
