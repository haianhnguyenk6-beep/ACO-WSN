"""V70 preregistered sequential evaluation; holdout opened only after seal.

V70 REUSES V69 offline Ridge model/calibration, no new offline training.
All online updates are local to one test topology and use only labels matured
before the decision. Validation is used solely for deployment policy selection.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import shutil
import statistics
import numpy as np
from v70_simulator import compare
ROOT = pathlib.Path(__file__).resolve().parent
V69 = ROOT / 'outputs_v69'
ARTIFACTS = ('protocol.json', 'model.json', 'calibration.json', 'validation.json', 'selection.json')

def sha(path: pathlib.Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf8')

def read_json(path):
    if not path.exists():
        raise FileNotFoundError(f'Required artifact missing: {path}')
    return json.loads(path.read_text(encoding='utf8'))

def protocol():
    return {'version': 'V70', 'scope': 'Incremental development on standalone V69; not original V47/V67 simulator.', 'offline_source': 'V69 Ridge checkpoint calibrated on 60 train and 30 calibration topologies; frozen before V70.', 'train_seeds': list(range(7000, 7060)), 'calibration_seeds': list(range(7100, 7130)), 'historical_validation_seeds': list(range(7200, 7212)), 'historical_holdout_seeds': list(range(7300, 7312)), 'v70_validation_seeds': list(range(7400, 7416)), 'v70_holdout_seeds': list(range(7500, 7516)), 'stream_scenarios': ['stationary', 'surge', 'collapse', 'hotspot_shift'], 'rounds': 44, 'shift_round': 21, 'history_rounds': 10, 'energy_target_horizon_rounds': 5, 'drift_monitor': {'baseline_history': 10, 'window': 6, 'min_round': 8, 'threshold': 0.23, 'consecutive': 2, 'single_alert': True}, 'online': {'algorithm': 'bounded anchored minibatch SGD on V69 Ridge coefficients', 'learning_rate': 0.035, 'steps_per_batch': 2, 'data': 'nominal energy from observed packet attempts', 'update_rule': 'after 5 COMPLETE simulated rounds of observation', 'when': 'only after drift alert', 'cooldown_rounds': 5, 'heuristic_q_multiplier': 1.25}, 'validation_gate': {'min_detected_drift_fraction': 0.75, 'max_stationary_false_alarms': 1, 'max_prechange_alarms': 1, 'min_updated_topologies': 7, 'min_route_changes': 3, 'min_nondegrading_post_packets': 13, 'min_post_packets_ratio': 1.0, 'max_post_energy_ratio': 0.995, 'min_alive_ratio': 1.0}, 'warning': 'Synthetic scenarios. Heuristic q inflation does NOT restore conformal validity under drift. Precommitted gate is empirical, not an external safety certificate.'}

def check_splits(cfg):
    keys = ('train_seeds', 'calibration_seeds', 'historical_validation_seeds', 'historical_holdout_seeds', 'v70_validation_seeds', 'v70_holdout_seeds')
    sets = [set(cfg[x]) for x in keys]
    if any((sets[i] & sets[j] for i in range(len(sets)) for j in range(i + 1, len(sets)))):
        raise ValueError('Topology seed overlap between data splits')
    if len(cfg['v70_holdout_seeds']) != len(set(cfg['v70_holdout_seeds'])):
        raise ValueError('Repeated holdout topology')
    return True

def paired_intervals(rows, draws=4000, seed=70070):
    if not rows:
        return {}
    n = len(rows)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, n, size=(draws, n))
    labels = {'post_packets_v70_minus_v69': ('v70_post_packets', 'v69_post_packets'), 'post_mj_per_packet_v70_minus_v69': ('v70_post_mj_packet', 'v69_post_mj_packet'), 'alive_v70_minus_v69': ('v70_alive', 'v69_alive')}
    result = {}
    for label, (a, b) in labels.items():
        differences = np.array([float(r[a] - r[b]) for r in rows])
        dist = differences[indices].mean(axis=1)
        result[label] = {'mean': round(float(differences.mean()), 6), '95pct_topology_bootstrap': [round(float(np.quantile(dist, 0.025)), 6), round(float(np.quantile(dist, 0.975)), 6)]}
    return result

def validation_selection(v, gate):
    frac = v['drift_detected'] / max(1, v['drift_topologies'])
    checks = {'drift_detection': frac >= gate['min_detected_drift_fraction'], 'stationary_false_alarms': v['stationary_false_alarms'] <= gate['max_stationary_false_alarms'], 'early_alerts': v['false_early_alarms'] <= gate['max_prechange_alarms'], 'online_updates': v['updated_topologies'] >= gate['min_updated_topologies'], 'nontrivial_actions': v['total_changes'] >= gate['min_route_changes'], 'post_delivery_pairs': v['nondegrading_post_delivery'] >= gate['min_nondegrading_post_packets'], 'post_delivery_mean': v['avg_v70_post_packets'] >= v['avg_v69_post_packets'] * gate['min_post_packets_ratio'], 'post_energy_mean': v['avg_v70_post_mj_packet'] <= v['avg_v69_post_mj_packet'] * gate['max_post_energy_ratio'], 'sensor_survival_mean': v['avg_v70_alive'] >= v['avg_v69_alive'] * gate['min_alive_ratio']}
    approved = all(checks.values())
    return {'approved': approved, 'selected_policy': 'v70_adaptive' if approved else 'v69_fixed_fallback', 'validation_gates': checks, 'source': 'V70 validation topology seeds ONLY; decision sealed before V70 holdout', 'caution': 'No causal proof of battery lifetime improvement; no post-drift conformal coverage guarantee.'}

def seal(folder):
    return {'version': 'V70', 'sha256': {name: sha(folder / name) for name in ARTIFACTS}, 'scope': 'Audit-only hash of pre-holdout files; no cryptographic signature or independent audit.'}

def verify_seal(folder):
    recorded = read_json(folder / 'seal_manifest.json')
    if set(recorded.get('sha256', {})) != set(ARTIFACTS):
        raise ValueError('Incomplete seal')
    for name in ARTIFACTS:
        if sha(folder / name) != recorded['sha256'][name]:
            raise ValueError(f'Pre-holdout SHA256 mismatch: {name}')
    return True

def train(folder):
    if any(((folder / name).exists() for name in ('protocol.json', 'seal_manifest.json', 'holdout.json'))):
        raise RuntimeError('Output exists. Use a new directory instead of replacing any protocol.')
    cfg = protocol()
    check_splits(cfg)
    from v69_benchmark import verify_seal as verify_v69
    verify_v69(V69)
    m = read_json(V69 / 'model.json')
    c = read_json(V69 / 'calibration.json')
    if m['schema'] != 'v69_ridge_energy_forecast_v1' or c['schema'] != 'v69_cluster_max_upper_v1':
        raise ValueError('V69 source model/calibration are incompatible')
    cfg['v69_model_sha256'] = sha(V69 / 'model.json')
    cfg['v69_calibration_sha256'] = sha(V69 / 'calibration.json')
    write_json(folder / 'protocol.json', cfg)
    shutil.copy2(V69 / 'model.json', folder / 'model.json')
    shutil.copy2(V69 / 'calibration.json', folder / 'calibration.json')
    print('V70 source frozen: V69 offline Ridge; no new offline fit; topology splits disjoint.')

def validation(folder):
    if (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation is sealed; use a fresh output folder.')
    cfg = read_json(folder / 'protocol.json')
    check_splits(cfg)
    m = read_json(folder / 'model.json')
    c = read_json(folder / 'calibration.json')
    v = compare(cfg['v70_validation_seeds'], m, c, cfg['rounds'], cfg['shift_round'])
    v['paired_ci'] = paired_intervals(v['rows'])
    choice = validation_selection(v, cfg['validation_gate'])
    write_json(folder / 'validation.json', v)
    write_json(folder / 'selection.json', choice)
    write_json(folder / 'seal_manifest.json', seal(folder))
    print('VALIDATION (16 independent topologies):', {k: x for k, x in v.items() if k not in ('rows', 'paired_ci')})
    print('PRE-HOLDOUT SELECTED:', choice['selected_policy'])
    print('Validation gates:', choice['validation_gates'])

def holdout(folder):
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already opened; cannot overwrite.')
    verify_seal(folder)
    cfg = read_json(folder / 'protocol.json')
    check_splits(cfg)
    choice = read_json(folder / 'selection.json')
    m = read_json(folder / 'model.json')
    c = read_json(folder / 'calibration.json')
    result = compare(cfg['v70_holdout_seeds'], m, c, cfg['rounds'], cfg['shift_round'])
    result['paired_ci'] = paired_intervals(result['rows'], seed=707070)
    result['deployed_policy'] = choice['selected_policy']
    result['deployed_avg_post_packets'] = result['avg_v70_post_packets'] if choice['approved'] else result['avg_v69_post_packets']
    result['deployed_avg_post_mj_packet'] = result['avg_v70_post_mj_packet'] if choice['approved'] else result['avg_v69_post_mj_packet']
    result['caution'] = 'V70 shadow is evaluated independently even when policy gate fails. V69 fallback equivalence is NOT an AI gain.'
    write_json(folder / 'holdout.json', result)
    print('HOLDOUT (16 independent topologies):', {k: x for k, x in result.items() if k not in ('rows', 'paired_ci')})
    print('HOLDOUT paired CI:', result['paired_ci'])

def main():
    p = argparse.ArgumentParser(description='V70 immutable staged benchmark')
    p.add_argument('--phase', choices=('train', 'validation', 'holdout', 'all'), default='all')
    p.add_argument('--out', type=pathlib.Path, default=pathlib.Path('outputs_v70'))
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.phase in ('train', 'all'):
        train(args.out)
    if args.phase in ('validation', 'all'):
        validation(args.out)
    if args.phase in ('holdout', 'all'):
        holdout(args.out)
if __name__ == '__main__':
    main()
