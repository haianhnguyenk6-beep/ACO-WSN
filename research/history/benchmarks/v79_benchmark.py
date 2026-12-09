"""V79 precommitted benchmark: freeze -> validation -> hash seal -> holdout.
The independent sampling unit is the physical topology seed, not each fault event.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, shutil, statistics
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v78_benchmark import verify_seal as verify_v78_seal, protocol as v78_protocol
from v78_recovery import RecoveryConfig
from v79_explorer import ExplorationConfig
from v79_simulator import simulate
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v78'
SEALED = ('protocol.json', 'model.json', 'calibration.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v78': 'v78_robust_recovery_shadow', 'v79': 'v79_recovery_explorer_shadow'}
METRICS = ('delivered', 'mj_packet', 'post_delivered', 'post_mj_packet', 'alive_end', 'connected_end', 'service_rounds_75', 'post_service_rounds_75', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round', 'longest_good_service_streak', 'longest_post_good_service_streak')

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def write(p, obj):
    Path(p).write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')

def protocol():
    prev = v78_protocol()
    return {'version': 'V79', 'title': 'Recovery-Aware ACO & Safe Nontrivial Exploration', 'source': 'Unmodified, frozen V78 model and calibration; V69 real reactive baseline', 'development_seeds': list(range(11600, 11608)), 'validation_seeds': list(range(11700, 11724)), 'holdout_seeds': list(range(11800, 11824)), 'historical_seeds': sorted(set(prev['historical_seeds'] + prev['development_seeds'] + prev['validation_seeds'] + prev['holdout_seeds'])), 'rounds': 44, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v78_cfg': asdict(RecoveryConfig()), 'v79_cfg': asdict(ExplorationConfig()), 'gate': {'min_topologies_with_changes': 4, 'min_accepted_rounds': 8, 'min_fault_service_nondegrading_pairs': 15, 'min_fault_delivery_nondegrading_pairs': 15, 'min_mean_service_gain_rounds': 0.15, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio_vs_v69': 1.003, 'max_mean_post_energy_ratio_vs_v78': 1.003, 'min_mean_connected_ratio': 1.0, 'min_mean_sink_alive_ratio': 1.0, 'min_mean_longest_streak_delta': 0.0, 'min_mean_first_three_low_delta': 0.0}, 'limitations': ['Projected relay loss is a routing proxy, not a real-world service guarantee', 'Fault scenarios and RF model are synthetic', 'One independent observation per topology', 'Validation only selects; holdout cannot revise thresholds or policy']}

def check_splits(p):
    historic = set(p['historical_seeds'])
    splits = ('development_seeds', 'validation_seeds', 'holdout_seeds')
    for i, key in enumerate(splits):
        seeds = p[key]
        if len(seeds) != len(set(seeds)) or set(seeds) & historic:
            raise ValueError('Seed collision: ' + key)
        for later in splits[i + 1:]:
            if set(seeds) & set(p[later]):
                raise ValueError('Seed split overlap')
    return True

def compare(seeds, model, calibration, p):
    rows = []
    for i, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[i % len(FAULT_MODES)]
        outcomes = {}
        for key, arm in ARMS.items():
            config = RecoveryConfig(**p['v78_cfg']) if key == 'v78' else ExplorationConfig(**p['v79_cfg']) if key == 'v79' else None
            outcomes[key] = simulate(seed, traffic, fault, arm, model, calibration, p['rounds'], config)
        base = outcomes['v69']
        if len({r['generated'] for r in outcomes.values()}) != 1:
            raise AssertionError('Traffic differed')
        if len({r['post_attempted'] for r in outcomes.values()}) != 1:
            raise AssertionError('Post fault traffic differed')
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
    out = {'topologies': len(rows), 'fault_topologies': len(faulty), 'no_fault_topologies': len(rows) - len(faulty), 'true_policy_changes': sum((r['v79_accepted_rounds'] for r in rows)), 'topologies_with_changes': sum((r['v79_accepted_rounds'] > 0 for r in rows)), 'changed_parents_total': sum((r['v79_changed_parent_nodes'] for r in rows)), 'fault_service_nondegrading_pairs': sum((r['v79_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in faulty)), 'fault_delivery_nondegrading_pairs': sum((r['v79_post_delivered'] >= r['v69_post_delivered'] for r in faulty)), 'fault_energy_nondegrading_pairs': sum((r['v79_post_mj_packet'] <= r['v69_post_mj_packet'] for r in faulty))}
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
        dif = np.asarray([r[f'v79_{met}'] - r[f'v69_{met}'] for r in rows], dtype=float)
        mean = dif[idx].mean(axis=1)
        out[met] = {'mean_v79_minus_v69': round(float(dif.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(mean, 0.025)), 7), round(float(np.quantile(mean, 0.975)), 7)]}
    return out

def select(v, g):
    ratio = lambda a, b: a / max(1e-12, b)
    checks = {'nontrivial_policy': v['true_policy_changes'] >= g['min_accepted_rounds'] and v['topologies_with_changes'] >= g['min_topologies_with_changes'], 'paired_service': v['fault_service_nondegrading_pairs'] >= g['min_fault_service_nondegrading_pairs'], 'paired_delivery': v['fault_delivery_nondegrading_pairs'] >= g['min_fault_delivery_nondegrading_pairs'], 'measured_service_gain': v['avg_fault_v79_post_service_rounds_75'] - v['avg_fault_v69_post_service_rounds_75'] >= g['min_mean_service_gain_rounds'], 'mean_delivered_ratio': ratio(v['avg_fault_v79_post_delivered'], v['avg_fault_v69_post_delivered']) >= g['min_mean_post_delivery_ratio'], 'mean_energy_vs_v69': ratio(v['avg_fault_v79_post_mj_packet'], v['avg_fault_v69_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v69'], 'mean_energy_vs_v78': ratio(v['avg_fault_v79_post_mj_packet'], v['avg_fault_v78_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v78'], 'connectivity': ratio(v['avg_fault_v79_mean_post_connected'], v['avg_fault_v69_mean_post_connected']) >= g['min_mean_connected_ratio'], 'sink_relay_survival': ratio(v['avg_fault_v79_sink_neighbor_alive_mean'], v['avg_fault_v69_sink_neighbor_alive_mean']) >= g['min_mean_sink_alive_ratio'], 'longest_service_streak': v['avg_fault_v79_longest_post_good_service_streak'] - v['avg_fault_v69_longest_post_good_service_streak'] >= g['min_mean_longest_streak_delta'], 'service_collapse_onset': v['avg_fault_v79_first_three_low_service_round'] - v['avg_fault_v69_first_three_low_service_round'] >= g['min_mean_first_three_low_delta']}
    approved = all(checks.values())
    return {'approved': approved, 'selected_policy': 'v79_recovery_explorer' if approved else 'v69_reactive_fallback', 'checks': checks, 'stage': 'Frozen validation decision; never changed after holdout', 'warning': 'Synthetic simulation screening is not a physical WSN reliability certification'}

def seal(folder):
    return {'version': 'V79', 'sha256': {n: sha(folder / n) for n in SEALED}}

def verify_seal(folder):
    folder = Path(folder)
    lock = read(folder / 'seal_manifest.json')
    if lock.get('version') != 'V79' or set(lock.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V79 seal')
    for name in SEALED:
        if sha(folder / name) != lock['sha256'][name]:
            raise ValueError('V79 seal mismatch: ' + name)
    return True

def freeze(folder):
    folder = Path(folder)
    if folder.exists():
        raise RuntimeError('Output exists; use fresh output')
    verify_v78_seal(SOURCE)
    cfg = protocol()
    check_splits(cfg)
    cfg['v78_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    for name in ('model.json', 'calibration.json'):
        cfg[f'source_{name}_sha256'] = sha(SOURCE / name)
    folder.mkdir(parents=True)
    write(folder / 'protocol.json', cfg)
    for name in ('model.json', 'calibration.json'):
        shutil.copy2(SOURCE / name, folder / name)
    print('V79 FROZEN: model/calibration, seeds, thresholds', flush=True)

def validate(folder):
    folder = Path(folder)
    if (folder / 'validation.json').exists() or (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already exists')
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    for name in ('model.json', 'calibration.json'):
        if sha(folder / name) != cfg[f'source_{name}_sha256']:
            raise ValueError('Frozen checkpoint changed')
    v = compare(cfg['validation_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg)
    v['fault_bootstrap'] = bootstrap([r for r in v['rows'] if r['fault_count'] > 0], 790079)
    write(folder / 'validation.json', v)
    write(folder / 'selection.json', select(v, cfg['gate']))
    write(folder / 'seal_manifest.json', seal(folder))
    print('V79 VALIDATION:', {k: v[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V79 SELECTED:', read(folder / 'selection.json'), flush=True)

def holdout(folder):
    folder = Path(folder)
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already exists')
    verify_seal(folder)
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    h = compare(cfg['holdout_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg)
    h['fault_bootstrap'] = bootstrap([r for r in h['rows'] if r['fault_count'] > 0], 790080)
    decision = read(folder / 'selection.json')
    h['deployed_policy'] = decision['selected_policy']
    h['deployed_metrics_arm'] = 'v79' if decision['approved'] else 'v69'
    h['notice'] = 'Held-out observations only; cannot change validation selection.'
    write(folder / 'holdout.json', h)
    for stage in ('validation', 'holdout'):
        rows = read(folder / (stage + '.json'))['rows']
        with (folder / (stage + '_pairs.csv')).open('w', newline='', encoding='utf-8') as fh:
            wr = csv.DictWriter(fh, fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)
    print('V79 HOLDOUT:', {k: h[k] for k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('V79 HOLDOUT BOOTSTRAP:', h['fault_bootstrap'], flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=('all', 'freeze', 'validation', 'holdout'), default='all')
    parser.add_argument('--out', type=Path, default=ROOT / 'outputs_v79')
    args = parser.parse_args()
    if args.phase in ('all', 'freeze'):
        freeze(args.out)
    if args.phase in ('all', 'validation'):
        validate(args.out)
    if args.phase in ('all', 'holdout'):
        holdout(args.out)
if __name__ == '__main__':
    main()
