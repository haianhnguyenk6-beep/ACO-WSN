"""V75 prospective paired benchmark; frozen validation decision before holdout.

The source V74 checkpoint and calibration are *not* retrained. Scenarios are
synthetic and topology seeds are independent; repeated rounds are NOT iid.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, shutil, statistics
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v74_benchmark import verify_seal as verify_v74_seal
from v74_balancer import SinkConfig
from v75_scheduler import CriticalConfig
from v75_simulator import simulate
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v74'
SEALED = ('protocol.json', 'model.json', 'calibration.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v74': 'v74_sink_aware_shadow', 'v75': 'v75_critical_scheduler_shadow'}
METRICS = ('delivered', 'mj_packet', 'post_delivered', 'post_mj_packet', 'alive_end', 'connected_end', 'service_rounds_75', 'post_service_rounds_75', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round')

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def write(p, obj):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')

def protocol():
    return {'version': 'V75', 'title': 'Critical Relay Protection & Predictive Energy Scheduling', 'source': 'V74 frozen V69 Ridge model and calibration, source V74 validation seal', 'v75_development_seeds': list(range(99000, 99008)), 'v75_validation_seeds': list(range(10300, 10324)), 'v75_holdout_seeds': list(range(10400, 10424)), 'historical_v74_dev_validation_holdout_seeds': list(range(9600, 9608)) + list(range(9700, 9724)) + list(range(9800, 9824)), 'rounds': 44, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'sink_definition': 'One-hop physical neighbor of sink; zero-energy sensor cannot relay', 'policy_observation': 'Current battery and faults observed at start of round; source packets only revealed after route choice', 'policy_v75': 'ACO candidates with single-relay failure impact, cumulative observed load, frozen Ridge proxy, gated route rotation', 'baseline': 'V69 reactive actual routed policy; V74 shadow secondary comparison; identical exogenous packets and faults', 'aggregation': 'Independent topology is resampling unit; rounds and fault schedules inside topology are not iid', 'v75_cfg': asdict(CriticalConfig()), 'v74_cfg': asdict(SinkConfig()), 'gate': {'min_changed_topologies': 3, 'min_accepted_rounds': 6, 'min_fault_delivery_nondegrading_pairs': 14, 'min_fault_service_nondegrading_pairs': 14, 'min_mean_post_delivery_ratio': 0.999, 'min_mean_post_service_ratio': 1.0, 'max_mean_post_energy_ratio_vs_v69': 0.995, 'max_mean_post_energy_ratio_vs_v74': 1.0, 'min_mean_sink_neighbor_alive_ratio': 1.0, 'min_mean_post_connected_ratio': 1.0, 'min_mean_service_survival_ratio': 1.0}, 'limitations': ['Simulation only; no real radio interference or retransmission', 'History-based battery lifetime proxy is not a calibrated remaining-life bound', 'Service threshold is a synthetic metric, not real deployment availability', 'No field certification; all holdout results are estimates on synthetic networks']}

def check_splits(cfg):
    historic = set(cfg['historical_v74_dev_validation_holdout_seeds'])
    names = ('v75_development_seeds', 'v75_validation_seeds', 'v75_holdout_seeds')
    for i, key in enumerate(names):
        values = cfg[key]
        if len(values) != len(set(values)) or set(values) & historic:
            raise ValueError('Seed collision in ' + key)
        for other in names[i + 1:]:
            if set(values) & set(cfg[other]):
                raise ValueError('V75 split overlap')
    return True

def compare(seeds, model, calibration, cfg):
    rows = []
    for index, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[index % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[index % len(FAULT_MODES)]
        runs = {}
        for arm, name in ARMS.items():
            c = None
            if arm == 'v74':
                c = SinkConfig(**cfg['v74_cfg'])
            elif arm == 'v75':
                c = CriticalConfig(**cfg['v75_cfg'])
            runs[arm] = simulate(seed, traffic, fault, name, model, calibration, cfg['rounds'], c)
        assert len({r['generated'] for r in runs.values()}) == 1
        assert len({r['post_attempted'] for r in runs.values()}) == 1
        assert all([tuple(((e['round'], tuple(e['failed_nodes'])) for e in x['fault_events'])) == tuple(((e['round'], tuple(e['failed_nodes'])) for e in runs['v69']['fault_events'])) for x in runs.values()])
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': runs['v75']['fault_count']}
        for arm, r in runs.items():
            for col in METRICS:
                row[f'{arm}_{col}'] = r[col]
            row[f'{arm}_accepted_rounds'] = r['accepted_rounds']
            row[f'{arm}_changed_parent_nodes'] = r['changed_parent_nodes']
            row[f'{arm}_search_rounds'] = r['repair_search_rounds']
        rows.append(row)
    fault = [r for r in rows if r['fault_count'] > 0]
    avg = lambda group, k: round(statistics.mean((r[k] for r in group)), 7) if group else 0.0
    out = {'topologies': len(rows), 'fault_topologies': len(fault), 'no_fault_topologies': len(rows) - len(fault), 'true_policy_changes': sum((r['v75_accepted_rounds'] for r in rows)), 'changed_parent_nodes': sum((r['v75_changed_parent_nodes'] for r in rows)), 'topologies_with_changes': sum((r['v75_accepted_rounds'] > 0 for r in rows)), 'fault_delivery_nondegrading_pairs': sum((r['v75_post_delivered'] >= r['v69_post_delivered'] for r in fault)), 'fault_service_nondegrading_pairs': sum((r['v75_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in fault)), 'fault_energy_nondegrading_pairs': sum((r['v75_post_mj_packet'] <= r['v69_post_mj_packet'] for r in fault))}
    for group, rr in (('all', rows), ('fault', fault)):
        for arm in ARMS:
            for col in METRICS:
                out[f'avg_{group}_{arm}_{col}'] = avg(rr, f'{arm}_{col}')
    out['rows'] = rows
    return out

def bootstrap(rows, seed, draws=2500):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(rows), size=(draws, len(rows)))
    out = {}
    for metric in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'first_three_low_service_round', 'sink_neighbor_alive_mean', 'mean_post_connected'):
        deltas = np.asarray([r['v75_' + metric] - r['v69_' + metric] for r in rows])
        sample = deltas[idx].mean(axis=1)
        out[metric] = {'mean_v75_minus_v69': round(float(deltas.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(sample, 0.025)), 7), round(float(np.quantile(sample, 0.975)), 7)]}
    return out

def select(v, gate):
    ratio = lambda a, b: a / max(1e-12, b)
    tests = {'actual_nontrivial_routes': v['true_policy_changes'] >= gate['min_accepted_rounds'] and v['topologies_with_changes'] >= gate['min_changed_topologies'], 'paired_delivery_guard': v['fault_delivery_nondegrading_pairs'] >= gate['min_fault_delivery_nondegrading_pairs'], 'paired_service_guard': v['fault_service_nondegrading_pairs'] >= gate['min_fault_service_nondegrading_pairs'], 'mean_delivery_guard': ratio(v['avg_fault_v75_post_delivered'], v['avg_fault_v69_post_delivered']) >= gate['min_mean_post_delivery_ratio'], 'mean_service_guard': ratio(v['avg_fault_v75_post_service_rounds_75'], v['avg_fault_v69_post_service_rounds_75']) >= gate['min_mean_post_service_ratio'], 'energy_vs_v69': ratio(v['avg_fault_v75_post_mj_packet'], v['avg_fault_v69_post_mj_packet']) <= gate['max_mean_post_energy_ratio_vs_v69'], 'energy_vs_v74': ratio(v['avg_fault_v75_post_mj_packet'], v['avg_fault_v74_post_mj_packet']) <= gate['max_mean_post_energy_ratio_vs_v74'], 'sink_relay_guard': ratio(v['avg_fault_v75_sink_neighbor_alive_mean'], v['avg_fault_v69_sink_neighbor_alive_mean']) >= gate['min_mean_sink_neighbor_alive_ratio'], 'reachability_guard': ratio(v['avg_fault_v75_mean_post_connected'], v['avg_fault_v69_mean_post_connected']) >= gate['min_mean_post_connected_ratio'], 'service_survival_guard': ratio(v['avg_fault_v75_first_three_low_service_round'], v['avg_fault_v69_first_three_low_service_round']) >= gate['min_mean_service_survival_ratio']}
    approved = all(tests.values())
    return {'approved': approved, 'selected_policy': 'v75_critical_scheduler' if approved else 'v69_reactive_fallback', 'checks': tests, 'stage': 'Validation only; sealed before holdout', 'warning': 'Simulation policy gate, not a safety or reliability certificate'}

def seal(folder):
    return {'version': 'V75', 'sha256': {n: sha(folder / n) for n in SEALED}}

def verify_seal(folder):
    folder = Path(folder)
    manifest = read(folder / 'seal_manifest.json')
    if manifest.get('version') != 'V75' or set(manifest.get('sha256', {})) != set(SEALED):
        raise ValueError('Bad V75 seal')
    for n in SEALED:
        if sha(folder / n) != manifest['sha256'][n]:
            raise ValueError('V75 seal mismatch ' + n)
    return True

def freeze(folder):
    folder = Path(folder)
    if folder.exists():
        raise RuntimeError('Output exists; use new output directory')
    verify_v74_seal(SOURCE)
    config = protocol()
    check_splits(config)
    config['source_v74_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    for name in ('model', 'calibration'):
        config['source_v74_' + name + '_sha256'] = sha(SOURCE / (name + '.json'))
    folder.mkdir(parents=True)
    write(folder / 'protocol.json', config)
    for n in ('model.json', 'calibration.json'):
        shutil.copy2(SOURCE / n, folder / n)
    print('V75 frozen source + protocol')

def validate(folder):
    folder = Path(folder)
    if (folder / 'validation.json').exists() or (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already run')
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    for name in ('model', 'calibration'):
        if sha(folder / (name + '.json')) != cfg['source_v74_' + name + '_sha256']:
            raise ValueError('Frozen checkpoint changed')
    val = compare(cfg['v75_validation_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg)
    val['fault_bootstrap'] = bootstrap([r for r in val['rows'] if r['fault_count'] > 0], 750075)
    write(folder / 'validation.json', val)
    decision = select(val, cfg['gate'])
    write(folder / 'selection.json', decision)
    write(folder / 'seal_manifest.json', seal(folder))
    print('VALIDATION', json.dumps({k: v for k, v in val.items() if k not in ('rows', 'fault_bootstrap')}))
    print('SELECTION', json.dumps(decision))

def holdout(folder):
    folder = Path(folder)
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already run')
    verify_seal(folder)
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    outcome = compare(cfg['v75_holdout_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg)
    outcome['fault_bootstrap'] = bootstrap([r for r in outcome['rows'] if r['fault_count'] > 0], 750076)
    decision = read(folder / 'selection.json')
    outcome['deployed_policy'] = decision['selected_policy']
    outcome['deployed_metrics_arm'] = 'v75' if decision['approved'] else 'v69'
    outcome['notice'] = 'V75 shadow if validation rejected. Holdout never used to select or tune policy.'
    write(folder / 'holdout.json', outcome)
    for phase in ('validation', 'holdout'):
        rows = read(folder / (phase + '.json'))['rows']
        with (folder / (phase + '_pairs.csv')).open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print('HOLDOUT', json.dumps({k: v for k, v in outcome.items() if k not in ('rows', 'fault_bootstrap')}))
    print('BOOTSTRAP', json.dumps(outcome['fault_bootstrap']))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=('freeze', 'validation', 'holdout', 'all'), default='all')
    parser.add_argument('--out', type=Path, default=ROOT / 'outputs_v75')
    args = parser.parse_args()
    if args.phase in ('freeze', 'all'):
        freeze(args.out)
    if args.phase in ('validation', 'all'):
        validate(args.out)
    if args.phase in ('holdout', 'all'):
        holdout(args.out)
if __name__ == '__main__':
    main()
