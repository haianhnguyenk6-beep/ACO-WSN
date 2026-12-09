"""V76 prospective benchmark. Validation selects policy *before* holdout opens.

All outcomes are synthetic simulation estimates, not real WSN certificates.
Each physical topology is one independent unit; per-round events are correlated.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, shutil, statistics
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v75_benchmark import verify_seal as verify_v75_seal
from v75_scheduler import CriticalConfig
from v76_lifetime import LifetimeConfig
from v76_simulator import simulate
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v75'
SEALED = ('protocol.json', 'model.json', 'calibration.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v75': 'v75_critical_scheduler_shadow', 'v76': 'v76_lifetime_shadow'}
METRICS = ('delivered', 'mj_packet', 'post_delivered', 'post_mj_packet', 'alive_end', 'connected_end', 'service_rounds_75', 'post_service_rounds_75', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round', 'longest_good_service_streak', 'longest_post_good_service_streak')

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def write(p, obj):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')

def protocol():
    return {'version': 'V76', 'title': 'Network Lifetime-Aware Multi-objective ACO & Adaptive Relay Scheduling', 'source': 'Frozen V75 model/calibration with V69 Ridge predictor (no retraining)', 'development_seeds': list(range(10500, 10508)), 'validation_seeds': list(range(10600, 10624)), 'holdout_seeds': list(range(10700, 10724)), 'historical_v75_seeds': list(range(99000, 99008)) + list(range(10300, 10324)) + list(range(10400, 10424)), 'rounds': 44, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v75_cfg': asdict(CriticalConfig()), 'v76_cfg': asdict(LifetimeConfig()), 'gate': {'min_topologies_with_changes': 3, 'min_accepted_rounds': 8, 'min_fault_service_nondegrading_pairs': 15, 'min_fault_delivery_nondegrading_pairs': 14, 'min_mean_post_service_gain_rounds': 0.25, 'min_mean_post_longest_streak_gain_rounds': 0.0, 'min_mean_first_three_low_gain_rounds': 0.0, 'min_mean_post_delivery_ratio': 0.999, 'max_mean_post_energy_ratio_vs_v69': 1.005, 'max_mean_post_energy_ratio_vs_v75': 1.01, 'min_mean_post_connected_ratio': 1.0, 'min_mean_sink_neighbor_alive_ratio': 1.0}, 'limits': ['Projected lifetime uses fixed historic load, NOT observed future', 'Synthesized relay-fault schedules and traffic, no RF fading', 'Physical topologies are independent units, rounds are not', 'No deployment guarantee; holdout only evaluates locked validation decision']}

def check_splits(cfg):
    prior = set(cfg['historical_v75_seeds'])
    keys = ('development_seeds', 'validation_seeds', 'holdout_seeds')
    for i, key in enumerate(keys):
        seeds = cfg[key]
        if len(seeds) != len(set(seeds)) or set(seeds) & prior:
            raise ValueError('Seed collision: ' + key)
        for other in keys[i + 1:]:
            if set(seeds) & set(cfg[other]):
                raise ValueError('Seed split overlap')
    return True

def compare(seeds, model, calibration, cfg):
    rows = []
    for index, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[index % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[index % len(FAULT_MODES)]
        run = {}
        for arm, name in ARMS.items():
            rc = CriticalConfig(**cfg['v75_cfg']) if arm == 'v75' else LifetimeConfig(**cfg['v76_cfg']) if arm == 'v76' else None
            run[arm] = simulate(seed, traffic, fault, name, model, calibration, cfg['rounds'], rc)
        base = run['v69']
        assert len({r['generated'] for r in run.values()}) == 1
        assert len({r['post_attempted'] for r in run.values()}) == 1
        assert all((tuple(((e['round'], tuple(e['failed_nodes'])) for e in r['fault_events'])) == tuple(((e['round'], tuple(e['failed_nodes'])) for e in base['fault_events'])) for r in run.values()))
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': run['v76']['fault_count']}
        for arm, r in run.items():
            for metric in METRICS:
                row[f'{arm}_{metric}'] = r[metric]
            row[f'{arm}_accepted_rounds'] = r['accepted_rounds']
            row[f'{arm}_changed_parent_nodes'] = r['changed_parent_nodes']
            row[f'{arm}_search_rounds'] = r['repair_search_rounds']
        rows.append(row)
    fault_rows = [r for r in rows if r['fault_count'] > 0]
    avg = lambda rr, k: round(float(statistics.mean((r[k] for r in rr))), 7) if rr else 0.0
    out = {'topologies': len(rows), 'fault_topologies': len(fault_rows), 'no_fault_topologies': len(rows) - len(fault_rows), 'true_policy_changes': sum((r['v76_accepted_rounds'] for r in rows)), 'topologies_with_changes': sum((r['v76_accepted_rounds'] > 0 for r in rows)), 'changed_parents_total': sum((r['v76_changed_parent_nodes'] for r in rows)), 'fault_service_nondegrading_pairs': sum((r['v76_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in fault_rows)), 'fault_delivery_nondegrading_pairs': sum((r['v76_post_delivered'] >= r['v69_post_delivered'] for r in fault_rows)), 'fault_energy_nondegrading_pairs': sum((r['v76_post_mj_packet'] <= r['v69_post_mj_packet'] for r in fault_rows))}
    for label, group in [('all', rows), ('fault', fault_rows)]:
        for arm in ARMS:
            for metric in METRICS:
                out[f'avg_{label}_{arm}_{metric}'] = avg(group, f'{arm}_{metric}')
    out['rows'] = rows
    return out

def bootstrap(rows, seed, draws=2500):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    draws_idx = rng.integers(0, len(rows), size=(draws, len(rows)))
    out = {}
    for metric in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'longest_post_good_service_streak', 'first_three_low_service_round', 'sink_neighbor_alive_mean', 'mean_post_connected'):
        delta = np.asarray([r['v76_' + metric] - r['v69_' + metric] for r in rows], dtype=float)
        means = delta[draws_idx].mean(axis=1)
        out[metric] = {'mean_v76_minus_v69': round(float(delta.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(means, 0.025)), 7), round(float(np.quantile(means, 0.975)), 7)]}
    return out

def select(v, g):
    ratio = lambda a, b: a / max(b, 1e-12)
    checks = {'actual_route_changes': v['true_policy_changes'] >= g['min_accepted_rounds'] and v['topologies_with_changes'] >= g['min_topologies_with_changes'], 'paired_service_guard': v['fault_service_nondegrading_pairs'] >= g['min_fault_service_nondegrading_pairs'], 'paired_delivery_guard': v['fault_delivery_nondegrading_pairs'] >= g['min_fault_delivery_nondegrading_pairs'], 'measured_service_improvement': v['avg_fault_v76_post_service_rounds_75'] - v['avg_fault_v69_post_service_rounds_75'] >= g['min_mean_post_service_gain_rounds'], 'longest_service_streak_guard': v['avg_fault_v76_longest_post_good_service_streak'] - v['avg_fault_v69_longest_post_good_service_streak'] >= g['min_mean_post_longest_streak_gain_rounds'], 'service_survival_guard': v['avg_fault_v76_first_three_low_service_round'] - v['avg_fault_v69_first_three_low_service_round'] >= g['min_mean_first_three_low_gain_rounds'], 'delivery_guard': ratio(v['avg_fault_v76_post_delivered'], v['avg_fault_v69_post_delivered']) >= g['min_mean_post_delivery_ratio'], 'energy_vs_v69': ratio(v['avg_fault_v76_post_mj_packet'], v['avg_fault_v69_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v69'], 'energy_vs_v75': ratio(v['avg_fault_v76_post_mj_packet'], v['avg_fault_v75_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v75'], 'connected_guard': ratio(v['avg_fault_v76_mean_post_connected'], v['avg_fault_v69_mean_post_connected']) >= g['min_mean_post_connected_ratio'], 'sink_guard': ratio(v['avg_fault_v76_sink_neighbor_alive_mean'], v['avg_fault_v69_sink_neighbor_alive_mean']) >= g['min_mean_sink_neighbor_alive_ratio']}
    approved = all(checks.values())
    return {'approved': approved, 'selected_policy': 'v76_lifetime_aware' if approved else 'v69_reactive_fallback', 'checks': checks, 'stage': 'Validation only; SHA-256 sealed before holdout', 'warning': 'Simulation decision gate, not a field reliability certificate'}

def seal(folder):
    return {'version': 'V76', 'sha256': {n: sha(folder / n) for n in SEALED}}

def verify_seal(folder):
    folder = Path(folder)
    manifest = read(folder / 'seal_manifest.json')
    if manifest.get('version') != 'V76' or set(manifest.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V76 seal')
    for n in SEALED:
        if sha(folder / n) != manifest['sha256'][n]:
            raise ValueError('V76 seal mismatch: ' + n)
    return True

def freeze(folder):
    folder = Path(folder)
    if folder.exists():
        raise RuntimeError('Output folder exists; create separate experiment')
    verify_v75_seal(SOURCE)
    cfg = protocol()
    check_splits(cfg)
    cfg['source_v75_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    for n in ('model.json', 'calibration.json'):
        cfg['source_' + n + '_sha256'] = sha(SOURCE / n)
    folder.mkdir(parents=True)
    write(folder / 'protocol.json', cfg)
    for n in ('model.json', 'calibration.json'):
        shutil.copy2(SOURCE / n, folder / n)
    print('FREEZE V76: protocol, model, calibration')

def validate(folder):
    folder = Path(folder)
    if (folder / 'validation.json').exists() or (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already run')
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    for n in ('model.json', 'calibration.json'):
        if sha(folder / n) != cfg['source_' + n + '_sha256']:
            raise ValueError('Frozen source modified: ' + n)
    v = compare(cfg['validation_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg)
    v['fault_bootstrap'] = bootstrap([r for r in v['rows'] if r['fault_count'] > 0], 760075)
    write(folder / 'validation.json', v)
    write(folder / 'selection.json', select(v, cfg['gate']))
    write(folder / 'seal_manifest.json', seal(folder))
    print('VALIDATION', json.dumps({k: value for k, value in v.items() if k not in ('rows', 'fault_bootstrap')}))
    print('SELECTION', json.dumps(read(folder / 'selection.json')))

def holdout(folder):
    folder = Path(folder)
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already run')
    verify_seal(folder)
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    h = compare(cfg['holdout_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg)
    h['fault_bootstrap'] = bootstrap([r for r in h['rows'] if r['fault_count'] > 0], 760076)
    decision = read(folder / 'selection.json')
    h['deployed_policy'] = decision['selected_policy']
    h['deployed_metrics_arm'] = 'v76' if decision['approved'] else 'v69'
    h['notice'] = 'Holdout is for independent reporting; shadow cannot overturn validation rejection.'
    write(folder / 'holdout.json', h)
    for phase in ('validation', 'holdout'):
        rows = read(folder / (phase + '.json'))['rows']
        with (folder / (phase + '_pairs.csv')).open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print('HOLDOUT', json.dumps({k: value for k, value in h.items() if k not in ('rows', 'fault_bootstrap')}))
    print('BOOTSTRAP', json.dumps(h['fault_bootstrap']))

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--phase', choices=('freeze', 'validation', 'holdout', 'all'), default='all')
    p.add_argument('--out', type=Path, default=ROOT / 'outputs_v76')
    a = p.parse_args()
    if a.phase in ('freeze', 'all'):
        freeze(a.out)
    if a.phase in ('validation', 'all'):
        validate(a.out)
    if a.phase in ('holdout', 'all'):
        holdout(a.out)
if __name__ == '__main__':
    main()
