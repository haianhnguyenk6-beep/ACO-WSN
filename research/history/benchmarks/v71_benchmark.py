"""V71 immutable train-free staged evaluation: freeze -> validation -> seal -> holdout.

V71 reuses frozen V69 offline Ridge and V70 traffic/online update mechanisms.
Novelty is the ensemble monitor and prospective dual-model guard.
Holdout selection cannot be changed after checking holdout, by construction.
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
from v71_simulator import compare
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v70'
ARTIFACTS = ('protocol.json', 'model.json', 'calibration.json', 'validation.json', 'selection.json')

def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def write(p: Path, obj: dict):
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')

def read(p: Path):
    if not p.is_file():
        raise FileNotFoundError(f'Missing benchmark artifact: {p}')
    return json.loads(p.read_text(encoding='utf-8'))

def protocol():
    return {'version': 'V71', 'description': 'Ensemble drift alert + retrospective prequential gates + frozen-model prospective veto', 'source': 'Standalone V70 package, not original V47/V67 simulation or real hardware', 'pilot_note': 'Previous 7700-7819 exploratory replay revealed route-count bug; final splits 7900/8000 are disjoint.', 'offline_train_seeds': list(range(7000, 7060)), 'offline_calibration_seeds': list(range(7100, 7130)), 'v69_validation_seeds': list(range(7200, 7212)), 'v69_holdout_seeds': list(range(7300, 7312)), 'v70_validation_seeds': list(range(7400, 7416)), 'v70_holdout_seeds': list(range(7500, 7516)), 'v71_development_seeds': list(range(7600, 7608)), 'v71_exploratory_validation_seeds': list(range(7700, 7720)), 'v71_exploratory_holdout_seeds': list(range(7800, 7820)), 'v71_validation_seeds': list(range(7900, 7920)), 'v71_holdout_seeds': list(range(8000, 8020)), 'stream_scenarios': ['stationary', 'surge', 'collapse', 'hotspot_shift'], 'rounds': 44, 'shift_round': 21, 'history_rounds': 10, 'forecast_horizon_rounds': 5, 'drift_ensemble': asdict(EnsembleConfig()), 'online_learner': 'frozen V69 Ridge + V70 delayed local minibatch updates', 'dual_model_guard': {'min_matured_updates': 2, 'prequential_online_mae_max_ratio': 1.02, 'candidate_seeds_offsets': [0, 911, 1889], 'offline_forecast_energy_allowance': 0.025, 'offline_reserve_tolerance_mj': 0.005, 'heuristic_uncertainty_multiplier': 1.25}, 'validation_gate': {'min_drift_detected_fraction': 0.7, 'max_stationary_false_alarms': 1, 'max_early_alarms': 1, 'max_stationary_false_alarms_relative_to_v70': 0, 'min_online_updated_topologies': 9, 'min_guard_accepted_rounds': 3, 'min_post_delivery_nonworse_pairs': 17, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio': 0.995, 'min_mean_alive_ratio': 1.0}, 'cautions': ['Detectors are correlated; voting is NOT a statistical certificate', 'The drift generator is known to experimenter, hidden from policies', 'The inflated calibration bound does NOT guarantee distribution-free coverage after drift', 'Holdout is new topology seeds but the family of synthetic scenarios is reused', 'Risk guard is heuristic; no hardware or battery aging validation']}

def check_splits(cfg):
    keys = [k for k in cfg if k.endswith('_seeds')]
    sets = [set(cfg[k]) for k in keys]
    if any((len(sets[i]) != len(cfg[keys[i]]) for i in range(len(keys)))):
        raise ValueError('Repeated topology in a split')
    if any((sets[i] & sets[j] for i in range(len(keys)) for j in range(i + 1, len(keys)))):
        raise ValueError('Topology seed overlap between split groups')
    return True

def paired_intervals(rows, draws=4000, seed=71071):
    rng = np.random.default_rng(seed)
    n = len(rows)
    if not n:
        return {}
    samples = rng.integers(0, n, size=(draws, n))
    metrics = {'post_packets_v71_minus_v69': ('v71_post_packets', 'v69_post_packets'), 'post_packets_v71_minus_v70_shadow': ('v71_post_packets', 'v70_post_packets'), 'post_mj_packet_v71_minus_v69': ('v71_post_mj_packet', 'v69_post_mj_packet'), 'post_mj_packet_v71_minus_v70_shadow': ('v71_post_mj_packet', 'v70_post_mj_packet'), 'alive_v71_minus_v69': ('v71_alive', 'v69_alive')}
    out = {}
    for name, (a, b) in metrics.items():
        vals = np.asarray([r[a] - r[b] for r in rows], dtype=float)
        dist = vals[samples].mean(axis=1)
        out[name] = {'mean': round(float(vals.mean()), 6), '95pct_topology_bootstrap': [round(float(np.quantile(dist, 0.025)), 6), round(float(np.quantile(dist, 0.975)), 6)]}
    return out

def select(validation: dict, gate: dict):
    v = validation
    criteria = {'ensemble_detects_drift': v['v71_drift_detected'] / max(1, v['drift_topologies']) >= gate['min_drift_detected_fraction'], 'few_stationary_false_alarms': v['v71_stationary_false_alarms'] <= gate['max_stationary_false_alarms'], 'no_worse_stationary_alarms_than_v70': v['v71_stationary_false_alarms'] <= v['v70_stationary_false_alarms'] + gate['max_stationary_false_alarms_relative_to_v70'], 'few_early_alarms': v['v71_early_alarms'] <= gate['max_early_alarms'], 'adaptation_actually_updated': v['v71_updated_topologies'] >= gate['min_online_updated_topologies'], 'nontrivial_safe_rerouting': v['v71_accepted_rounds'] >= gate['min_guard_accepted_rounds'], 'delivered_packets_pair_safety': v['v71_post_delivery_nonworse_pairs'] >= gate['min_post_delivery_nonworse_pairs'], 'delivered_packets_mean_safety': v['avg_v71_post_packets'] >= v['avg_v69_post_packets'] * gate['min_mean_post_delivery_ratio'], 'post_energy_gain': v['avg_v71_post_mj_packet'] <= v['avg_v69_post_mj_packet'] * gate['max_mean_post_energy_ratio'], 'sensor_survival_mean': v['avg_v71_alive'] >= v['avg_v69_alive'] * gate['min_mean_alive_ratio']}
    ok = all(criteria.values())
    return {'approved': ok, 'selected_policy': 'v71_ensemble' if ok else 'v69_fixed_fallback', 'validation_checks': criteria, 'source': 'V71 validation ONLY; before opening V71 holdout', 'scientific_caveat': 'This is a conservative acceptance gate, not a distribution-free or hardware safety proof.'}

def seal(folder: Path):
    return {'version': 'V71', 'sha256': {name: digest(folder / name) for name in ARTIFACTS}, 'warning': 'Integrity hashes are not a signed third-party audit.'}

def verify_seal(folder: Path):
    rec = read(folder / 'seal_manifest.json')
    if set(rec.get('sha256', {})) != set(ARTIFACTS):
        raise ValueError('Incomplete V71 seal')
    for name in ARTIFACTS:
        if digest(folder / name) != rec['sha256'][name]:
            raise ValueError(f'V71 seal mismatch: {name}')
    return True

def freeze(folder: Path):
    if any(((folder / n).exists() for n in ['protocol.json', 'seal_manifest.json', 'holdout.json'])):
        raise RuntimeError('Existing benchmark output; use a fresh directory')
    from v70_benchmark import verify_seal as verify_v70
    verify_v70(SOURCE)
    cfg = protocol()
    check_splits(cfg)
    cfg['source_v70_model_sha256'] = digest(SOURCE / 'model.json')
    cfg['source_v70_calibration_sha256'] = digest(SOURCE / 'calibration.json')
    cfg['source_v70_seal_sha256'] = digest(SOURCE / 'seal_manifest.json')
    write(folder / 'protocol.json', cfg)
    shutil.copy2(SOURCE / 'model.json', folder / 'model.json')
    shutil.copy2(SOURCE / 'calibration.json', folder / 'calibration.json')
    print('Frozen V69 Ridge from verified V70 source; no offline retraining for V71')

def validate(folder: Path):
    if (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already sealed; use another output')
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    if digest(SOURCE / 'model.json') != cfg['source_v70_model_sha256']:
        raise ValueError('Source checkpoint was changed')
    if digest(SOURCE / 'calibration.json') != cfg['source_v70_calibration_sha256']:
        raise ValueError('Source calibration was changed')
    v = compare(cfg['v71_validation_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg['rounds'], cfg['shift_round'], EnsembleConfig(**cfg['drift_ensemble']))
    v['paired_ci'] = paired_intervals(v['rows'])
    choice = select(v, cfg['validation_gate'])
    write(folder / 'validation.json', v)
    write(folder / 'selection.json', choice)
    write(folder / 'seal_manifest.json', seal(folder))
    print('V71 VALIDATION:', {k: x for k, x in v.items() if k not in ('rows', 'paired_ci')})
    print('PRE-HOLDOUT DECISION:', choice)

def holdout(folder: Path):
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout exists; cannot overwrite')
    verify_seal(folder)
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    choice = read(folder / 'selection.json')
    h = compare(cfg['v71_holdout_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), cfg['rounds'], cfg['shift_round'], EnsembleConfig(**cfg['drift_ensemble']))
    h['paired_ci'] = paired_intervals(h['rows'], seed=710710)
    h['deployed_policy'] = choice['selected_policy']
    h['deployed_avg_post_packets'] = h['avg_v71_post_packets'] if choice['approved'] else h['avg_v69_post_packets']
    h['deployed_avg_post_mj_packet'] = h['avg_v71_post_mj_packet'] if choice['approved'] else h['avg_v69_post_mj_packet']
    h['warning'] = 'Shadow performance is NOT deployment performance after fallback; holdout was never used to tune gates.'
    write(folder / 'holdout.json', h)
    print('V71 HOLDOUT:', {k: x for k, x in h.items() if k not in ('rows', 'paired_ci')})
    print('Paired topology CIs:', h['paired_ci'])

def main():
    parser = argparse.ArgumentParser(description='V71 preregistered staged evaluation')
    parser.add_argument('--phase', choices=['freeze', 'validation', 'holdout', 'all'], default='all')
    parser.add_argument('--out', type=Path, default=Path('outputs_v71'))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.phase in ('freeze', 'all'):
        freeze(args.out)
    if args.phase in ('validation', 'all'):
        validate(args.out)
    if args.phase in ('holdout', 'all'):
        holdout(args.out)
if __name__ == '__main__':
    main()
