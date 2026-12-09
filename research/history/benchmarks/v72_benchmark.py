"""Immutable staged V72 experiment: freeze -> validation -> seal -> holdout.

Never tune thresholds based on holdout. Statistics resample entire topology,
not correlated packet rounds or nodes within a topology.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np
from v71_ensemble import EnsembleConfig
from v72_guard import GuardConfig
from v72_pareto import SearchConfig
from v72_simulator import compare
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v71'
ARTIFACTS = ('protocol.json', 'model.json', 'calibration.json', 'validation.json', 'selection.json')

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def protocol():
    return {'version': 'V72', 'title': 'Multi-objective Pareto ACO with drift-aware dual-model safety gate', 'source': 'V71 standalone simulator and frozen V69 Ridge; NOT recovered original V47/V67 code', 'predecessor_v71_validation_seeds': list(range(7900, 7920)), 'predecessor_v71_holdout_seeds': list(range(8000, 8020)), 'v72_smoke_development_seeds': [8200, 8201, 8202], 'v72_validation_seeds': list(range(8400, 8424)), 'v72_holdout_seeds': list(range(8500, 8524)), 'scenarios': ['stationary', 'surge', 'collapse', 'hotspot_shift'], 'rounds': 44, 'shift_round': 21, 'forecast_horizon': 5, 'drift_ensemble': asdict(EnsembleConfig()), 'search': asdict(SearchConfig()), 'guard': asdict(GuardConfig()), 'validation_gate': {'min_detected_drift_fraction': 0.7, 'max_stationary_alarms': 2, 'min_topologies_with_actual_reroute': 3, 'min_actual_reroute_rounds': 5, 'min_post_delivery_nondegrading_pairs': 21, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio': 0.998, 'min_mean_alive_ratio': 1.0}, 'integrity': 'Validation+selection sealed with SHA-256 before holdout. Hashes not third-party signatures.', 'limitations': ['Only synthetic 5x5 WSNs and pre-specified traffic-family scenarios', 'Fault fragility score is a one-relay-tree-failure proxy without rerouting', 'Forward forecast uncertainty bounds may fail after distribution shift', 'ACO front and guard do not guarantee more delivered packets or lifetime', 'Seeds are disjoint, but simulator family/hyperparameters are shared across versions']}

def check_splits(cfg):
    keys = [k for k in cfg if k.endswith('_seeds')]
    sets = [set(cfg[k]) for k in keys]
    for k, s in zip(keys, sets):
        if len(s) != len(cfg[k]):
            raise ValueError('Duplicate seed in ' + k)
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            if sets[i] & sets[j]:
                raise ValueError('Reused topology in ' + keys[i] + ' and ' + keys[j])
    return True

def paired_ci(rows, seed=72072, draws=3500):
    if not rows:
        return {}
    n = len(rows)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(draws, n))
    out = {}
    for label, a, b in [('post_packets_v72_minus_v69', 'v72_post_packets', 'v69_post_packets'), ('post_mj_packet_v72_minus_v69', 'v72_post_mj_packet', 'v69_post_mj_packet'), ('alive_v72_minus_v69', 'v72_alive', 'v69_alive'), ('post_packets_v72_minus_v71', 'v72_post_packets', 'v71_post_packets'), ('post_mj_packet_v72_minus_v71', 'v72_post_mj_packet', 'v71_post_mj_packet')]:
        values = np.array([r[a] - r[b] for r in rows], dtype=float)
        samples = values[idx].mean(axis=1)
        out[label] = {'mean': round(float(values.mean()), 8), '95pct_topology_bootstrap': [round(float(np.quantile(samples, 0.025)), 8), round(float(np.quantile(samples, 0.975)), 8)]}
    return out

def select(validation, gate):
    v = validation
    rules = {'drift_detection': v['v72_detected_drift'] / max(1, v['drift_topologies']) >= gate['min_detected_drift_fraction'], 'stationary_alerts': v['v72_stationary_alerts'] <= gate['max_stationary_alarms'], 'real_policy_route_changes': v['v72_topologies_with_real_changes'] >= gate['min_topologies_with_actual_reroute'] and v['v72_route_change_rounds'] >= gate['min_actual_reroute_rounds'], 'paired_delivery_guard': v['v72_post_delivery_nonworse_pairs'] >= gate['min_post_delivery_nondegrading_pairs'], 'mean_post_delivery_guard': v['avg_v72_post_packets'] >= v['avg_v69_post_packets'] * gate['min_mean_post_delivery_ratio'], 'mean_post_energy_gain': v['avg_v72_post_mj_packet'] <= v['avg_v69_post_mj_packet'] * gate['max_mean_post_energy_ratio'], 'mean_alive_guard': v['avg_v72_alive'] >= v['avg_v69_alive'] * gate['min_mean_alive_ratio']}
    approved = all(rules.values())
    return {'approved': approved, 'selected_policy': 'v72_pareto' if approved else 'v69_fixed_fallback', 'validation_checks': rules, 'source': 'Only V72 validation, determined and sealed before V72 holdout', 'caveat': 'Scientific confidence is limited by synthetic modeling; these rules are not a safety certificate.'}

def seal(folder):
    return {'version': 'V72', 'sha256': {k: digest(folder / k) for k in ARTIFACTS}, 'purpose': 'Detect changes to training checkpoint, protocol, validation and policy approval before holdout'}

def verify_seal(folder):
    record = read(folder / 'seal_manifest.json')
    if record.get('version') != 'V72' or set(record.get('sha256', {})) != set(ARTIFACTS):
        raise ValueError('Incomplete V72 validation seal')
    for k in ARTIFACTS:
        if digest(folder / k) != record['sha256'][k]:
            raise ValueError('V72 seal mismatch: ' + k)
    return True

def freeze(folder):
    if any(((folder / x).exists() for x in ('protocol.json', 'seal_manifest.json', 'holdout.json'))):
        raise RuntimeError('Output exists; use fresh directory, never overwrite historical evidence')
    from v71_benchmark import verify_seal as verify_v71
    verify_v71(SOURCE)
    cfg = protocol()
    check_splits(cfg)
    cfg['source_v71_model_sha256'] = digest(SOURCE / 'model.json')
    cfg['source_v71_calibration_sha256'] = digest(SOURCE / 'calibration.json')
    cfg['source_v71_seal_sha256'] = digest(SOURCE / 'seal_manifest.json')
    folder.mkdir(parents=True, exist_ok=True)
    write(folder / 'protocol.json', cfg)
    shutil.copy2(SOURCE / 'model.json', folder / 'model.json')
    shutil.copy2(SOURCE / 'calibration.json', folder / 'calibration.json')
    print('V72 frozen: inherited sealed V71 checkpoint and calibration')

def run_group(folder, cfg, group):
    return compare(cfg[f'v72_{group}_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg['rounds'], cfg['shift_round'], EnsembleConfig(**cfg['drift_ensemble']), SearchConfig(**cfg['search']), GuardConfig(**cfg['guard']))

def validate(folder):
    if (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already sealed')
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    if digest(folder / 'model.json') != cfg['source_v71_model_sha256'] or digest(folder / 'calibration.json') != cfg['source_v71_calibration_sha256']:
        raise ValueError('Frozen model changed')
    v = run_group(folder, cfg, 'validation')
    v['paired_ci'] = paired_ci(v['rows'])
    choice = select(v, cfg['validation_gate'])
    write(folder / 'validation.json', v)
    write(folder / 'selection.json', choice)
    write(folder / 'seal_manifest.json', seal(folder))
    print('V72 validation:', {k: v for k, v in v.items() if k not in ('rows', 'paired_ci')})
    print('PRE-HOLDOUT APPROVAL:', choice)

def holdout(folder):
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout exists; cannot overwrite')
    verify_seal(folder)
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    choice = read(folder / 'selection.json')
    h = run_group(folder, cfg, 'holdout')
    h['paired_ci'] = paired_ci(h['rows'], seed=720720)
    h['deployed_policy'] = choice['selected_policy']
    h['deployed_avg_post_packets'] = h['avg_v72_post_packets'] if choice['approved'] else h['avg_v69_post_packets']
    h['deployed_avg_post_mj_packet'] = h['avg_v72_post_mj_packet'] if choice['approved'] else h['avg_v69_post_mj_packet']
    h['warning'] = 'Shadow V72 outcomes are not deployment outcomes if validation fell back to V69.'
    write(folder / 'holdout.json', h)
    print('V72 HOLDOUT:', {k: v for k, v in h.items() if k not in ('rows', 'paired_ci')})
    print('Confidence intervals:', h['paired_ci'])

def main():
    ap = argparse.ArgumentParser(description='Immutable V72 validation -> holdout benchmark')
    ap.add_argument('--phase', choices=['freeze', 'validation', 'holdout', 'all'], default='all')
    ap.add_argument('--out', type=Path, default=ROOT / 'outputs_v72')
    args = ap.parse_args()
    if args.phase in ('freeze', 'all'):
        freeze(args.out)
    if args.phase in ('validation', 'all'):
        validate(args.out)
    if args.phase in ('holdout', 'all'):
        holdout(args.out)
if __name__ == '__main__':
    main()
