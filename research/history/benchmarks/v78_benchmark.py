"""V78 prespecified policy gate: freeze -> validation -> SHA seal -> holdout.

Topology is unit of resampling; results are synthetic, not field certification.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, shutil, statistics
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v77_benchmark import verify_seal as verify_v77_seal
from v77_service import ServiceConfig
from v78_recovery import RecoveryConfig
from v78_simulator import simulate
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v77'
SEALED = ('protocol.json', 'model.json', 'calibration.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v77': 'v77_service_shadow', 'v78': 'v78_robust_recovery_shadow'}
METRICS = ('delivered', 'mj_packet', 'post_delivered', 'post_mj_packet', 'alive_end', 'connected_end', 'service_rounds_75', 'post_service_rounds_75', 'mean_post_connected', 'sink_neighbor_alive_end', 'sink_neighbor_alive_mean', 'first_three_low_service_round', 'longest_good_service_streak', 'longest_post_good_service_streak')

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def write(p, x):
    Path(p).write_text(json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')

def protocol():
    return {'version': 'V78', 'title': 'Robust Service Guarantee & Adaptive Fault Recovery', 'source': 'Frozen V77 checkpoint/calibration, independent V69 reactive baseline', 'development_seeds': list(range(11300, 11308)), 'validation_seeds': list(range(11400, 11424)), 'holdout_seeds': list(range(11500, 11524)), 'historical_seeds': list(range(99000, 99008)) + list(range(10300, 10324)) + list(range(10400, 10424)) + list(range(10500, 10508)) + list(range(10600, 10624)) + list(range(10700, 10724)) + list(range(11000, 11008)) + list(range(11100, 11124)) + list(range(11200, 11224)), 'rounds': 44, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v77_cfg': asdict(ServiceConfig()), 'v78_cfg': asdict(RecoveryConfig()), 'gate': {'min_topologies_with_changes': 3, 'min_accepted_rounds': 8, 'min_fault_service_nondegrading_pairs': 15, 'min_fault_delivery_nondegrading_pairs': 15, 'min_mean_service_gain_rounds': 0.15, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio_vs_v69': 1.005, 'max_mean_post_energy_ratio_vs_v77': 1.01, 'min_mean_connected_ratio': 1.0, 'min_mean_sink_alive_ratio': 1.0, 'min_mean_longest_streak_delta': 0.0, 'min_mean_first_three_low_delta': 0.0, 'min_mean_service_streak_gain': 0.0}, 'limits': ['Virtual-relay stress is a proxy; cannot certify packet delivery under real failure', 'Future failures are private to simulator; no real wireless RF channel', 'Synthetic topology, not independent physical network trials', 'Selection only via validation; holdout cannot change outcome']}

def check_splits(cfg):
    old = set(cfg['historical_seeds'])
    keys = ('development_seeds', 'validation_seeds', 'holdout_seeds')
    for i, k in enumerate(keys):
        seeds = cfg[k]
        if len(seeds) != len(set(seeds)) or set(seeds) & old:
            raise ValueError('Seed collision: ' + k)
        for nxt in keys[i + 1:]:
            if set(seeds) & set(cfg[nxt]):
                raise ValueError('Seed split overlap')
    return True

def compare(seeds, model, calibration, cfg):
    rows = []
    for i, seed in enumerate(seeds):
        traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
        fault = FAULT_MODES[i % len(FAULT_MODES)]
        result = {}
        for a, policy in ARMS.items():
            conf = ServiceConfig(**cfg['v77_cfg']) if a == 'v77' else RecoveryConfig(**cfg['v78_cfg']) if a == 'v78' else None
            result[a] = simulate(seed, traffic, fault, policy, model, calibration, cfg['rounds'], conf)
        b = result['v69']
        assert len({r['generated'] for r in result.values()}) == 1
        assert len({r['post_attempted'] for r in result.values()}) == 1
        assert all(([(e['round'], e['failed_nodes']) for e in r['fault_events']] == [(e['round'], e['failed_nodes']) for e in b['fault_events']] for r in result.values()))
        row = {'seed': seed, 'traffic': traffic, 'fault_mode': fault, 'fault_count': result['v78']['fault_count']}
        for arm, res in result.items():
            for met in METRICS:
                row[f'{arm}_{met}'] = res[met]
            row[f'{arm}_accepted_rounds'] = res['accepted_rounds']
            row[f'{arm}_changed_parent_nodes'] = res['changed_parent_nodes']
            row[f'{arm}_search_rounds'] = res['repair_search_rounds']
        rows.append(row)
    faulty = [r for r in rows if r['fault_count'] > 0]
    avg = lambda rr, k: round(statistics.mean((r[k] for r in rr)), 7) if rr else 0.0
    out = {'topologies': len(rows), 'fault_topologies': len(faulty), 'no_fault_topologies': len(rows) - len(faulty), 'true_policy_changes': sum((r['v78_accepted_rounds'] for r in rows)), 'topologies_with_changes': sum((r['v78_accepted_rounds'] > 0 for r in rows)), 'changed_parents_total': sum((r['v78_changed_parent_nodes'] for r in rows)), 'fault_service_nondegrading_pairs': sum((r['v78_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in faulty)), 'fault_delivery_nondegrading_pairs': sum((r['v78_post_delivered'] >= r['v69_post_delivered'] for r in faulty)), 'fault_energy_nondegrading_pairs': sum((r['v78_post_mj_packet'] <= r['v69_post_mj_packet'] for r in faulty))}
    for label, group in (('all', rows), ('fault', faulty)):
        for arm in ARMS:
            for met in METRICS:
                out[f'avg_{label}_{arm}_{met}'] = avg(group, f'{arm}_{met}')
    out['rows'] = rows
    return out

def bootstrap(rows, seed, draws=2500):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(rows), size=(draws, len(rows)))
    out = {}
    for met in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'longest_post_good_service_streak', 'first_three_low_service_round', 'sink_neighbor_alive_mean', 'mean_post_connected'):
        delta = np.asarray([r[f'v78_{met}'] - r[f'v69_{met}'] for r in rows], dtype=float)
        means = delta[idx].mean(axis=1)
        out[met] = {'mean_v78_minus_v69': round(float(delta.mean()), 7), '95pct_topology_bootstrap': [round(float(np.quantile(means, 0.025)), 7), round(float(np.quantile(means, 0.975)), 7)]}
    return out

def select(v, g):
    ratio = lambda a, b: a / max(1e-12, b)
    checks = {'nontrivial_real_route_changes': v['true_policy_changes'] >= g['min_accepted_rounds'] and v['topologies_with_changes'] >= g['min_topologies_with_changes'], 'paired_service_guard': v['fault_service_nondegrading_pairs'] >= g['min_fault_service_nondegrading_pairs'], 'paired_delivery_guard': v['fault_delivery_nondegrading_pairs'] >= g['min_fault_delivery_nondegrading_pairs'], 'measured_service_gain': v['avg_fault_v78_post_service_rounds_75'] - v['avg_fault_v69_post_service_rounds_75'] >= g['min_mean_service_gain_rounds'], 'delivery_ratio_guard': ratio(v['avg_fault_v78_post_delivered'], v['avg_fault_v69_post_delivered']) >= g['min_mean_post_delivery_ratio'], 'energy_vs_v69': ratio(v['avg_fault_v78_post_mj_packet'], v['avg_fault_v69_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v69'], 'energy_vs_v77': ratio(v['avg_fault_v78_post_mj_packet'], v['avg_fault_v77_post_mj_packet']) <= g['max_mean_post_energy_ratio_vs_v77'], 'connectivity_guard': ratio(v['avg_fault_v78_mean_post_connected'], v['avg_fault_v69_mean_post_connected']) >= g['min_mean_connected_ratio'], 'sink_relays_guard': ratio(v['avg_fault_v78_sink_neighbor_alive_mean'], v['avg_fault_v69_sink_neighbor_alive_mean']) >= g['min_mean_sink_alive_ratio'], 'service_streak_guard': v['avg_fault_v78_longest_post_good_service_streak'] - v['avg_fault_v69_longest_post_good_service_streak'] >= g['min_mean_longest_streak_delta'], 'low_service_onset_guard': v['avg_fault_v78_first_three_low_service_round'] - v['avg_fault_v69_first_three_low_service_round'] >= g['min_mean_first_three_low_delta']}
    allowed = all(checks.values())
    return {'approved': allowed, 'selected_policy': 'v78_robust_recovery' if allowed else 'v69_reactive_fallback', 'checks': checks, 'stage': 'Validation-only selection; frozen before holdout', 'warning': 'Simulation safety gate is not a field safety certificate'}

def seal(folder):
    return {'version': 'V78', 'sha256': {n: sha(folder / n) for n in SEALED}}

def verify_seal(folder):
    folder = Path(folder)
    manifest = read(folder / 'seal_manifest.json')
    if manifest.get('version') != 'V78' or set(manifest.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V78 seal')
    for name in SEALED:
        if sha(folder / name) != manifest['sha256'][name]:
            raise ValueError('V78 seal mismatch: ' + name)
    return True

def freeze(folder):
    folder = Path(folder)
    if folder.exists():
        raise RuntimeError('Output folder exists; use fresh directory')
    verify_v77_seal(SOURCE)
    cfg = protocol()
    check_splits(cfg)
    cfg['v77_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    for n in ('model.json', 'calibration.json'):
        cfg[f'source_{n}_sha256'] = sha(SOURCE / n)
    folder.mkdir(parents=True)
    write(folder / 'protocol.json', cfg)
    for n in ('model.json', 'calibration.json'):
        shutil.copy2(SOURCE / n, folder / n)
    print('FREEZE V78: protocol, model, calibration', flush=True)

def validate(folder):
    folder = Path(folder)
    if (folder / 'validation.json').exists() or (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already run')
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    for n in ('model.json', 'calibration.json'):
        if sha(folder / n) != cfg[f'source_{n}_sha256']:
            raise ValueError('Frozen source changed: ' + n)
    v = compare(cfg['validation_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg)
    v['fault_bootstrap'] = bootstrap([r for r in v['rows'] if r['fault_count'] > 0], 770077)
    write(folder / 'validation.json', v)
    write(folder / 'selection.json', select(v, cfg['gate']))
    write(folder / 'seal_manifest.json', seal(folder))
    print('VALIDATION V78:', {k: a for k, a in v.items() if k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('SELECTION:', read(folder / 'selection.json'), flush=True)

def holdout(folder):
    folder = Path(folder)
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already run')
    verify_seal(folder)
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    h = compare(cfg['holdout_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg)
    h['fault_bootstrap'] = bootstrap([r for r in h['rows'] if r['fault_count'] > 0], 770078)
    decision = read(folder / 'selection.json')
    h['deployed_policy'] = decision['selected_policy']
    h['deployed_metrics_arm'] = 'v78' if decision['approved'] else 'v69'
    h['notice'] = 'Holdout is independent reporting; never used to revise validation gate.'
    write(folder / 'holdout.json', h)
    for stage in ('validation', 'holdout'):
        rows = read(folder / (stage + '.json'))['rows']
        with (folder / (stage + '_pairs.csv')).open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print('HOLDOUT V78:', {k: a for k, a in h.items() if k in ('topologies', 'fault_topologies', 'true_policy_changes', 'fault_service_nondegrading_pairs', 'fault_delivery_nondegrading_pairs')}, flush=True)
    print('BOOTSTRAP:', h['fault_bootstrap'], flush=True)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--phase', choices=('freeze', 'validation', 'holdout', 'all'), default='all')
    p.add_argument('--out', type=Path, default=ROOT / 'outputs_v78')
    a = p.parse_args()
    if a.phase in ('all', 'freeze'):
        freeze(a.out)
    if a.phase in ('all', 'validation'):
        validate(a.out)
    if a.phase in ('all', 'holdout'):
        holdout(a.out)
if __name__ == '__main__':
    main()
