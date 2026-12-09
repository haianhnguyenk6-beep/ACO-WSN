"""Reproducible V74: preregister -> validation -> SHA-256 seal -> holdout.

Run in a new output directory. Never overwrite old validation or holdout.
A passing validation gate is NOT a real-world engineering certificate.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, shutil, random, statistics
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v73_benchmark import verify_seal as verify_source_seal
from v74_balancer import SinkConfig
from v74_simulator import compare
from v73_faults import FAULT_MODES
from v70_stream import STREAM_SCENARIOS
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v73'
SEALED = ('protocol.json', 'model.json', 'calibration.json', 'validation.json', 'selection.json')

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def write(p, obj):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')

def protocol():
    return {'version': 'V74', 'title': 'Sink-Aware Energy Balancing & Lifetime Recovery', 'inherited_model': 'Frozen V69 Ridge checkpoint via V73 seal; no retraining or holdout leakage', 'prior_development_seeds': list(range(9300, 9318)), 'prior_v73_validation_seeds': list(range(9000, 9024)), 'prior_v73_holdout_seeds': list(range(9100, 9124)), 'v74_development_seeds': list(range(9600, 9608)), 'v74_validation_seeds': list(range(9700, 9724)), 'v74_holdout_seeds': list(range(9800, 9824)), 'rounds': 44, 'history_rows': 10, 'forecast_horizon': 5, 'fault_modes': list(FAULT_MODES), 'traffic_modes': list(STREAM_SCENARIOS), 'baseline': 'V69 reactive each round, same battery/fault/traffic seed, not frozen no-rerouting control', 'sink_definition': 'Nodes with direct radio links to sink; sink has infinite battery', 'activity_unit': 'One topology independently generated; no independence claimed for multiple rounds within one topology', 'event_policy': 'Current node failure observed at start of round; trace revealed only AFTER route decision', 'selection_metric': 'Mean post-event mJ per delivered packet on fault topology, with delivery/service guards', 'sink_cfg': asdict(SinkConfig()), 'validation_gate': {'min_changed_topologies': 3, 'min_changed_rounds': 5, 'min_fault_post_delivery_nondegrading_pairs': 15, 'min_fault_post_service_nondegrading_pairs': 15, 'min_average_post_delivery_ratio': 0.998, 'max_average_post_energy_ratio': 0.995, 'min_average_sink_relay_alive_ratio': 1.0, 'min_average_post_service_ratio': 1.0, 'min_average_post_connected_ratio': 1.0}, 'limitations': ['All simulations synthetic 5x5 static sensor graphs', 'Battery/packet model excludes radio interference, retransmits, and hardware timing', 'Sink lifetime is a historical load proxy, not a calibrated remaining-life bound', 'Fixed exogenous failures in environment, no future event information to policy', 'No guarantee of extending actual physical WSN lifetime', 'Independent seeds do not substitute independent deployment datasets']}

def check_splits(cfg):
    pools = [(k, set(cfg[k])) for k in cfg if k.endswith('_seeds')]
    for i, (a, sa) in enumerate(pools):
        if len(sa) != len(cfg[a]):
            raise ValueError('Duplicate seed in ' + a)
        for b, sb in pools[i + 1:]:
            if sa & sb:
                raise ValueError('Reused topology across ' + a + ' and ' + b)
    return True

def bootstrap(rows, seed, draws=3000):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(rows), (draws, len(rows)))
    metrics = ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'alive_end', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round')
    out = {}
    for metric in metrics:
        diffs = np.asarray([row['v74_' + metric] - row['v69_' + metric] for row in rows], float)
        sampled = diffs[idx].mean(axis=1)
        out[metric] = {'mean_delta_v74_minus_v69': round(float(diffs.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(sampled, 0.025)), 7), round(float(np.quantile(sampled, 0.975)), 7)]}
    return out

def select(v, gate):
    n = v['fault_topologies']
    assert n > 0
    rules = {'actual_policy_changes': v['topologies_with_changes'] >= gate['min_changed_topologies'] and v['true_policy_changes'] >= gate['min_changed_rounds'], 'paired_packet_guard': v['fault_post_delivery_nonworse_pairs'] >= gate['min_fault_post_delivery_nondegrading_pairs'], 'paired_service_guard': v['fault_service_nonworse_pairs'] >= gate['min_fault_post_service_nondegrading_pairs'], 'mean_delivery_guard': v['avg_fault_v74_post_delivered'] >= v['avg_fault_v69_post_delivered'] * gate['min_average_post_delivery_ratio'], 'mean_energy_gain': v['avg_fault_v74_post_mj_packet'] <= v['avg_fault_v69_post_mj_packet'] * gate['max_average_post_energy_ratio'], 'mean_sink_relay_guard': v['avg_fault_v74_sink_neighbor_alive_end'] >= v['avg_fault_v69_sink_neighbor_alive_end'] * gate['min_average_sink_relay_alive_ratio'], 'mean_service_guard': v['avg_fault_v74_post_service_rounds_75'] >= v['avg_fault_v69_post_service_rounds_75'] * gate['min_average_post_service_ratio'], 'mean_reachability_guard': v['avg_fault_v74_mean_post_connected'] >= v['avg_fault_v69_mean_post_connected'] * gate['min_average_post_connected_ratio']}
    approved = all(rules.values())
    return {'approved': approved, 'selected_policy': 'v74_sink_aware' if approved else 'v69_reactive_fallback', 'checks': rules, 'phase': 'Validation only; computed and sealed before holdout', 'warning': 'Simulation gate, not field safety certification'}

def seal(folder):
    return {'version': 'V74', 'sha256': {name: sha(folder / name) for name in SEALED}, 'integrity': 'Frozen pre-holdout model, protocol and selection'}

def verify_seal(folder):
    p = Path(folder)
    rec = read(p / 'seal_manifest.json')
    if rec.get('version') != 'V74' or set(rec.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V74 seal inventory')
    for name in SEALED:
        if sha(p / name) != rec['sha256'][name]:
            raise ValueError('V74 seal mismatch: ' + name)
    return True

def freeze(folder):
    folder = Path(folder)
    if folder.exists():
        raise RuntimeError('Output folder exists: use a fresh one')
    verify_source_seal(SOURCE)
    cfg = protocol()
    check_splits(cfg)
    cfg['source_v73_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    cfg['source_v73_model_sha256'] = sha(SOURCE / 'model.json')
    cfg['source_v73_calibration_sha256'] = sha(SOURCE / 'calibration.json')
    folder.mkdir(parents=True)
    write(folder / 'protocol.json', cfg)
    for n in ('model.json', 'calibration.json'):
        shutil.copy2(SOURCE / n, folder / n)
    print('V74 frozen protocol and source checkpoint')

def group(folder, cfg, phase):
    return compare(cfg[f'v74_{phase}_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), rounds=cfg['rounds'], repair_cfg=SinkConfig(**cfg['sink_cfg']))

def validate(folder):
    folder = Path(folder)
    if (folder / 'validation.json').exists() or (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already sealed')
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    for n in ('model', 'calibration'):
        if sha(folder / (n + '.json')) != cfg[f'source_v73_{n}_sha256']:
            raise ValueError('Inherited ' + n + ' changed')
    val = group(folder, cfg, 'validation')
    val['fault_only_bootstrap'] = bootstrap([r for r in val['rows'] if r['fault_count'] > 0], seed=740074)
    choice = select(val, cfg['validation_gate'])
    write(folder / 'validation.json', val)
    write(folder / 'selection.json', choice)
    write(folder / 'seal_manifest.json', seal(folder))
    print('VALIDATION', json.dumps({k: v for k, v in val.items() if k not in ('rows', 'fault_only_bootstrap')}))
    print('SEALED SELECTION', choice)

def holdout(folder):
    folder = Path(folder)
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already exists')
    verify_seal(folder)
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    choice = read(folder / 'selection.json')
    res = group(folder, cfg, 'holdout')
    res['fault_only_bootstrap'] = bootstrap([r for r in res['rows'] if r['fault_count'] > 0], seed=740075)
    res['deployed_policy'] = choice['selected_policy']
    for metric in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'sink_neighbor_alive_end', 'alive_end', 'mean_post_connected', 'first_three_low_service_round'):
        arm = 'v74' if choice['approved'] else 'v69'
        res['deployed_avg_fault_' + metric] = res[f'avg_fault_{arm}_{metric}']
    res['note'] = 'Shadow mode when V74 not selected from validation; no post-holdout policy tuning.'
    write(folder / 'holdout.json', res)
    for phase in ('validation', 'holdout'):
        rows = read(folder / (phase + '.json'))['rows']
        with (folder / (phase + '_pairs.csv')).open('w', newline='', encoding='utf8') as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print('HOLDOUT', json.dumps({k: v for k, v in res.items() if k not in ('rows', 'fault_only_bootstrap')}))
    print('BOOTSTRAP', res['fault_only_bootstrap'])

def main():
    parser = argparse.ArgumentParser(description='V74 preregistered sink-aware WSN benchmark')
    parser.add_argument('--phase', choices=('freeze', 'validation', 'holdout', 'all'), default='all')
    parser.add_argument('--out', type=Path, default=ROOT / 'outputs_v74')
    args = parser.parse_args()
    if args.phase in ('freeze', 'all'):
        freeze(args.out)
    if args.phase in ('validation', 'all'):
        validate(args.out)
    if args.phase in ('holdout', 'all'):
        holdout(args.out)
if __name__ == '__main__':
    main()
