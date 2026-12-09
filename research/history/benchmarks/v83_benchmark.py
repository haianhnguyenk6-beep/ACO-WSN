"""V83 preregistered synthetic benchmark: calibration -> validation/seal -> holdout.

No holdout-driven retuning. Physical topology (not repeated fault schedule)
remains the independent sample. Gates mean simulator policy eligibility only.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, shutil, statistics
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v82_benchmark import verify_seal as verify_previous_seal, protocol as previous_protocol, sha, read, write, _wilson_upper, _empirical_quantile
from v82_simulator import simulate as simulate_v82
from v83_simulator import simulate
from v82_stability import StabilityConfig, validate_stability_risk
from v83_reliability import ReliabilityConfig, validate_reliability_calibration
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v82'
SEALED = ('protocol.json', 'model.json', 'calibration.json', 'calibration_risk.json', 'calibration_pairs.csv', 'calibration_manifest.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v82': 'v82_service_stability_shadow', 'v83': 'v83_reliability_shadow'}
METRICS = ('delivered', 'mj_packet', 'post_delivered', 'post_mj_packet', 'alive_end', 'connected_end', 'service_rounds_75', 'post_service_rounds_75', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round', 'longest_good_service_streak', 'longest_post_good_service_streak')

def protocol():
    previous = previous_protocol()
    history = sorted(set(previous['historical_seeds'] + previous['development_seeds'] + previous['risk_calibration_seeds'] + previous['validation_seeds'] + previous['holdout_seeds']))
    return {'version': 'V83', 'title': 'Reliability-Constrained ACO & Adaptive Service Recovery', 'source': 'Frozen V82 and V81 synthetic model/risk checkpoints; independent V83 risk screen', 'historical_seeds': history, 'development_seeds': list(range(13100, 13108)), 'risk_calibration_seeds': list(range(13200, 13224)), 'validation_seeds': list(range(13300, 13324)), 'holdout_seeds': list(range(13400, 13424)), 'rounds': 44, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v82_cfg': asdict(StabilityConfig()), 'v83_cfg': asdict(ReliabilityConfig()), 'risk_algorithm': {'confidence': 0.8, 'quantile_alpha': 0.2, 'definition': 'V82-vs-V69 topology-level harm on independent calibration networks'}, 'gate': {'min_topologies_with_changes': 4, 'min_accepted_rounds': 8, 'min_fault_service_nondegrading_pairs': 15, 'min_fault_delivery_nondegrading_pairs': 15, 'min_mean_service_gain_rounds': 0.1, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio_vs_v69': 1.003, 'max_mean_post_energy_ratio_vs_v82': 1.003, 'min_mean_connected_ratio': 1.0, 'min_mean_sink_alive_ratio': 1.0, 'min_mean_longest_streak_delta': 0.0, 'min_mean_first_three_low_delta': 0.0}, 'limitations': ['Not a safety guarantee or field hardware evidence', 'Calibrated on synthetic independent topologies, not specific route/fault condition', 'Virtual relay failure is a counterfactual surrogate with no physical repair', 'No holdout changes to the configured gate, risk or decision policy']}

def check_splits(p):
    seen = set(p['historical_seeds'])
    for key in ('development_seeds', 'risk_calibration_seeds', 'validation_seeds', 'holdout_seeds'):
        vv = p[key]
        if len(vv) != len(set(vv)) or any((x in seen for x in vv)):
            raise ValueError('Seed collision: ' + key)
        seen.update(vv)
    return True

def fitted_risk(rows, alpha=0.2):
    faulty = [r for r in rows if r['fault_count'] > 0]
    if len(faulty) < 10:
        raise ValueError('Too few independent fault topologies')
    srv = [max(0.0, r['v69_post_service_rounds_75'] - r['v82_post_service_rounds_75']) for r in faulty]
    pkt = [max(0.0, (r['v69_post_delivered'] - r['v82_post_delivered']) / max(1, r['v69_post_delivered'])) for r in faulty]
    bad = sum((x > 0 or y > 0 for x, y in zip(srv, pkt)))
    rate = bad / len(faulty)
    upper = _wilson_upper(bad, len(faulty))
    q_srv = _empirical_quantile(srv, alpha)
    q_pkt = _empirical_quantile(pkt, alpha)
    extra = round(max(0.002, min(0.025, 0.022 * (1 - 0.55 * upper))), 7)
    service = round(max(0.035, min(0.12, 0.115 * (1 - 0.3 * upper))), 7)
    packet = round(max(0.001, min(0.004, 0.0035 * (1 - 0.3 * upper))), 7)
    result = {'version': 'V83', 'n_calibration_topologies': len(rows), 'n_fault_topologies': len(faulty), 'bad_pair_topologies': bad, 'observed_harm_rate': round(rate, 7), 'risk_rate_wilson_upper': round(upper, 7), 'service_harm_quantile_rounds': q_srv, 'delivery_harm_quantile_fraction': round(q_pkt, 7), 'max_extra_virtual_loss': extra, 'service_loss_screen': service, 'packet_loss_screen': packet, 'confidence': 0.8, 'alpha': alpha, 'method': 'Wilson-modulated conservative proxy using V82 calibration harms', 'caveat': 'NOT route-conditional statistical calibration or WSN safety guarantee'}
    validate_reliability_calibration(result)
    return result

def _source_risks():
    return (read(ROOT / 'outputs_v81/calibration_risk.json'), read(SOURCE / 'calibration_risk.json'))

def calibration_pairs(seeds, model, calibration, p):
    v81risk, v82risk = _source_risks()
    rows = []
    for i, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[i % len(FAULT_MODES)]
        b = simulate_v82(seed, traffic, fault, 'v69_reactive', model, calibration, p['rounds'])
        c = simulate_v82(seed, traffic, fault, 'v82_service_stability_shadow', model, calibration, p['rounds'], StabilityConfig(**p['v82_cfg']), risk_calibration=v81risk, stability_calibration=v82risk)
        if [z['attempted'] for z in b['trace']] != [z['attempted'] for z in c['trace']]:
            raise AssertionError('Traffic mismatch')
        if [(e['round'], e['failed_nodes']) for e in b['fault_events']] != [(e['round'], e['failed_nodes']) for e in c['fault_events']]:
            raise AssertionError('Fault mismatch')
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': b['fault_count']}
        for label, r in (('v69', b), ('v82', c)):
            for k in ('post_service_rounds_75', 'post_delivered', 'post_mj_packet'):
                row[label + '_' + k] = r[k]
        row['v82_accepted_rounds'] = c['accepted_rounds']
        rows.append(row)
    return rows

def compare(seeds, model, calibration, p, reliability_risk):
    validate_reliability_calibration(reliability_risk)
    v81risk, v82risk = _source_risks()
    rows = []
    for i, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[i % len(FAULT_MODES)]
        results = {}
        for label, arm in ARMS.items():
            cfg = StabilityConfig(**p['v82_cfg']) if label == 'v82' else ReliabilityConfig(**p['v83_cfg']) if label == 'v83' else None
            results[label] = simulate(seed, traffic, fault, arm, model, calibration, p['rounds'], cfg, risk_calibration=v81risk if label != 'v69' else None, stability_calibration=v82risk if label != 'v69' else None, reliability_calibration=reliability_risk if label == 'v83' else None)
        baseline = results['v69']
        if len({tuple((x['attempted'] for x in r['trace'])) for r in results.values()}) != 1:
            raise AssertionError('Traffic mismatch')
        sig = lambda r: [(e['round'], e['failed_nodes']) for e in r['fault_events']]
        if any((sig(r) != sig(baseline) for r in results.values())):
            raise AssertionError('Fault mismatch')
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': baseline['fault_count']}
        for label, r in results.items():
            for metric in METRICS:
                row[label + '_' + metric] = r[metric]
            for metric, new in (('accepted_rounds', 'accepted_rounds'), ('changed_parent_nodes', 'changed_parent_nodes'), ('search_rounds', 'repair_search_rounds')):
                row[label + '_' + metric] = r[new]
        rows.append(row)
    faulty = [r for r in rows if r['fault_count'] > 0]
    avg = lambda rr, key: round(statistics.mean((r[key] for r in rr)), 7) if rr else 0.0
    result = {'topologies': len(rows), 'fault_topologies': len(faulty), 'no_fault_topologies': len(rows) - len(faulty), 'true_policy_changes': sum((r['v83_accepted_rounds'] for r in rows)), 'topologies_with_changes': sum((r['v83_accepted_rounds'] > 0 for r in rows)), 'changed_parents_total': sum((r['v83_changed_parent_nodes'] for r in rows)), 'fault_service_nondegrading_pairs': sum((r['v83_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in faulty)), 'fault_delivery_nondegrading_pairs': sum((r['v83_post_delivered'] >= r['v69_post_delivered'] for r in faulty)), 'fault_energy_nondegrading_pairs': sum((r['v83_post_mj_packet'] <= r['v69_post_mj_packet'] for r in faulty))}
    for group, subset in (('all', rows), ('fault', faulty)):
        for label in ARMS:
            for metric in METRICS:
                result[f'avg_{group}_{label}_{metric}'] = avg(subset, label + '_' + metric)
    result['rows'] = rows
    return result

def bootstrap(rows, seed, draws=2500):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(rows), size=(draws, len(rows)))
    out = {}
    for metric in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'longest_post_good_service_streak', 'first_three_low_service_round', 'sink_neighbor_alive_mean', 'mean_post_connected'):
        delta = np.array([r['v83_' + metric] - r['v69_' + metric] for r in rows], float)
        means = delta[idx].mean(axis=1)
        out[metric] = {'mean_v83_minus_v69': round(float(delta.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(means, 0.025)), 7), round(float(np.quantile(means, 0.975)), 7)]}
    return out

def select(v, g):
    ratio = lambda a, b: a / max(1e-12, b)
    checks = {'nontrivial_policy': v['true_policy_changes'] >= g['min_accepted_rounds'] and v['topologies_with_changes'] >= g['min_topologies_with_changes'], 'paired_service': v['fault_service_nondegrading_pairs'] >= g['min_fault_service_nondegrading_pairs'], 'paired_delivery': v['fault_delivery_nondegrading_pairs'] >= g['min_fault_delivery_nondegrading_pairs'], 'measured_service_gain': v['avg_fault_v83_post_service_rounds_75'] - v['avg_fault_v69_post_service_rounds_75'] >= g['min_mean_service_gain_rounds'], 'mean_delivery_ratio': ratio(v['avg_fault_v83_post_delivered'], v['avg_fault_v69_post_delivered']) >= g['min_mean_post_delivery_ratio'], 'energy_vs_v69': ratio(v['avg_fault_v83_post_mj_packet'], v['avg_fault_v69_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v69'], 'energy_vs_v82': ratio(v['avg_fault_v83_post_mj_packet'], v['avg_fault_v82_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v82'], 'connectivity': ratio(v['avg_fault_v83_mean_post_connected'], v['avg_fault_v69_mean_post_connected']) >= g['min_mean_connected_ratio'], 'sink_relay_survival': ratio(v['avg_fault_v83_sink_neighbor_alive_mean'], v['avg_fault_v69_sink_neighbor_alive_mean']) >= g['min_mean_sink_alive_ratio'], 'longest_streak': v['avg_fault_v83_longest_post_good_service_streak'] - v['avg_fault_v69_longest_post_good_service_streak'] >= g['min_mean_longest_streak_delta'], 'service_collapse_onset': v['avg_fault_v83_first_three_low_service_round'] - v['avg_fault_v69_first_three_low_service_round'] >= g['min_mean_first_three_low_delta']}
    approved = all(checks.values())
    return {'approved': approved, 'selected_policy': 'v83_reliability' if approved else 'v69_reactive_fallback', 'checks': checks, 'stage': 'Frozen before first holdout read', 'warning': 'Synthetic simulator eligibility only; no real-world WSN certificate'}

def _verify_calibration(folder):
    folder = Path(folder)
    lock = read(folder / 'calibration_manifest.json')
    expected = ('protocol.json', 'model.json', 'calibration.json', 'calibration_risk.json', 'calibration_pairs.csv')
    if set(lock.get('sha256', {})) != set(expected):
        raise ValueError('Incomplete V83 calibration manifest')
    for name in expected:
        if sha(folder / name) != lock['sha256'][name]:
            raise ValueError('Calibration changed: ' + name)
    verify_previous_seal(SOURCE)
    p = read(folder / 'protocol.json')
    for name, actual in (('v82_seal_sha256', sha(SOURCE / 'seal_manifest.json')), ('v82_risk_sha256', sha(SOURCE / 'calibration_risk.json')), ('v81_risk_sha256', sha(ROOT / 'outputs_v81/calibration_risk.json'))):
        if p[name] != actual:
            raise ValueError('Source checkpoint changed: ' + name)
    validate_reliability_calibration(read(folder / 'calibration_risk.json'))
    return True

def verify_seal(folder):
    folder = Path(folder)
    lock = read(folder / 'seal_manifest.json')
    if lock.get('version') != 'V83' or set(lock.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V83 seal')
    for name in SEALED:
        if sha(folder / name) != lock['sha256'][name]:
            raise ValueError('V83 seal mismatch: ' + name)
    _verify_calibration(folder)
    return True

def freeze(folder):
    folder = Path(folder)
    if folder.exists():
        raise RuntimeError('Output exists; choose fresh directory')
    verify_previous_seal(SOURCE)
    p = protocol()
    check_splits(p)
    p['v82_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    p['v82_risk_sha256'] = sha(SOURCE / 'calibration_risk.json')
    p['v81_risk_sha256'] = sha(ROOT / 'outputs_v81/calibration_risk.json')
    for n in ('model.json', 'calibration.json'):
        p['source_' + n + '_sha256'] = sha(SOURCE / n)
    folder.mkdir(parents=True)
    write(folder / 'protocol.json', p)
    for n in ('model.json', 'calibration.json'):
        shutil.copy2(SOURCE / n, folder / n)
    print('V83 FREEZE: new seeds, validation gate and inherited model fixed', flush=True)

def calibrate(folder):
    folder = Path(folder)
    if (folder / 'calibration_manifest.json').exists() or (folder / 'validation.json').exists():
        raise RuntimeError('Calibration already completed')
    p = read(folder / 'protocol.json')
    check_splits(p)
    verify_previous_seal(SOURCE)
    for n in ('model.json', 'calibration.json'):
        if sha(folder / n) != p['source_' + n + '_sha256']:
            raise ValueError('Model changed')
    rows = calibration_pairs(p['risk_calibration_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p)
    risk = fitted_risk(rows, p['risk_algorithm']['quantile_alpha'])
    write(folder / 'calibration_risk.json', risk)
    with (folder / 'calibration_pairs.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    names = ('protocol.json', 'model.json', 'calibration.json', 'calibration_risk.json', 'calibration_pairs.csv')
    write(folder / 'calibration_manifest.json', {'sha256': {n: sha(folder / n) for n in names}})
    print('V83 CALIBRATION:', risk, flush=True)

def validate(folder):
    folder = Path(folder)
    if (folder / 'validation.json').exists() or (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation exists')
    _verify_calibration(folder)
    p = read(folder / 'protocol.json')
    check_splits(p)
    val = compare(p['validation_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p, read(folder / 'calibration_risk.json'))
    val['fault_bootstrap'] = bootstrap([r for r in val['rows'] if r['fault_count'] > 0], 830080)
    write(folder / 'validation.json', val)
    write(folder / 'selection.json', select(val, p['gate']))
    write(folder / 'seal_manifest.json', {'version': 'V83', 'sha256': {n: sha(folder / n) for n in SEALED}})
    print('V83 VALIDATION:', {k: val[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V83 SELECTION:', read(folder / 'selection.json'), flush=True)

def holdout(folder):
    folder = Path(folder)
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already read')
    verify_seal(folder)
    p = read(folder / 'protocol.json')
    check_splits(p)
    ho = compare(p['holdout_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), p, read(folder / 'calibration_risk.json'))
    ho['fault_bootstrap'] = bootstrap([r for r in ho['rows'] if r['fault_count'] > 0], 830081)
    choice = read(folder / 'selection.json')
    ho['deployed_policy'] = choice['selected_policy']
    ho['deployed_metrics_arm'] = 'v83' if choice['approved'] else 'v69'
    ho['note'] = 'Holdout could not modify risk budget, config, gate or selection.'
    write(folder / 'holdout.json', ho)
    for split in ('validation', 'holdout'):
        rows = read(folder / (split + '.json'))['rows']
        with (folder / (split + '_pairs.csv')).open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print('V83 HOLDOUT:', {k: ho[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V83 BOOTSTRAP:', ho['fault_bootstrap'], flush=True)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--phase', choices=('all', 'freeze', 'calibration', 'validation', 'holdout'), default='all')
    p.add_argument('--out', type=Path, default=ROOT / 'outputs_v83')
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
