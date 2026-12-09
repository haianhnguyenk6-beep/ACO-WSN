"""Staged research protocol, with a SHA-256 pre-holdout seal.

This is an audit seal, not a signature or an independently reviewed proof.
The baseline belongs to the V69/V68 standalone simulator (NOT historical V47).
"""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import statistics
import numpy as np
from v69_model import fit_model, calibrate
from v69_simulator import compare
FILES_TO_SEAL = ('protocol.json', 'model.json', 'calibration.json', 'validation.json', 'selection.json')

def protocol():
    return {'version': 'V69', 'scope': 'Standalone V68 simulator; NOT V47/V67 historical code.', 'train_seeds': list(range(7000, 7060)), 'calibration_seeds': list(range(7100, 7130)), 'validation_seeds': list(range(7200, 7212)), 'holdout_seeds': list(range(7300, 7312)), 'scenarios': ['steady', 'heterogeneous', 'hotspot'], 'rounds': 32, 'ridge_penalty': 3.0, 'risk_alpha': 0.15, 'ants': 4, 'aco_iterations': 3, 'min_gain_mj': 0.012, 'energy_allowance': 0.04, 'validation_gate': {'min_nondegrading_delivered': 11, 'mean_packets_ratio_min': 1.0, 'mean_mj_packet_ratio_max': 0.995, 'mean_alive_ratio_min': 1.0, 'min_route_changes': 3, 'min_topologies_with_changes': 2}, 'warning': 'No change of model/thresholds is allowed after viewing validation when claiming a blind holdout. Synthetic model only.'}

def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')

def read_json(path):
    if not path.exists():
        raise FileNotFoundError(f'Missing prerequisite: {path}')
    return json.loads(path.read_text(encoding='utf-8'))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def seal(folder):
    return {'version': 'V69', 'files': {name: sha(folder / name) for name in FILES_TO_SEAL}, 'note': 'Audit-only SHA256 manifest, generated from validation artifacts BEFORE first holdout run. Not a digital signature.'}

def verify_seal(folder):
    recorded = read_json(folder / 'seal_manifest.json')
    for name in FILES_TO_SEAL:
        if recorded['files'].get(name) != sha(folder / name):
            raise ValueError(f'Pre-holdout seal mismatch: {name}. Do not run holdout with a modified model/gate.')
    return True

def aggregate_confidence_intervals(rows, draws=2000, seed=690069):
    n = len(rows)
    if not n:
        return {}
    packet_delta = np.asarray([r['v69_packets'] - r['base_packets'] for r in rows], dtype=float)
    energy_delta = np.asarray([r['v69_energy_mj_packet'] - r['base_energy_mj_packet'] for r in rows], dtype=float)
    idx = np.random.default_rng(seed).integers(0, n, size=(draws, n))

    def summary(v):
        sims = v[idx].mean(axis=1)
        return {'mean': round(float(v.mean()), 6), '95pct_topology_bootstrap': [round(float(np.quantile(sims, 0.025)), 6), round(float(np.quantile(sims, 0.975)), 6)]}
    return {'packets_delta_v69_minus_base': summary(packet_delta), 'energy_per_packet_delta_v69_minus_base': summary(energy_delta)}

def validation_selection(result, rules):
    rows = result['rows']
    n_nondegrading = sum((r['v69_packets'] >= r['base_packets'] for r in rows))
    changed_networks = sum((r['changes'] > 0 for r in rows))
    passed = {'delivered_pair_gate': n_nondegrading >= rules['min_nondegrading_delivered'], 'mean_packets_gate': result['avg_v69_packets'] >= result['avg_base_packets'] * rules['mean_packets_ratio_min'], 'mean_energy_gate': result['avg_v69_mj_packet'] <= result['avg_base_mj_packet'] * rules['mean_mj_packet_ratio_max'], 'alive_gate': result['avg_v69_alive'] >= result['avg_base_alive'] * rules['mean_alive_ratio_min'], 'nontrivial_route_gate': result['total_changes'] >= rules['min_route_changes'] and changed_networks >= rules['min_topologies_with_changes']}
    approved = all(passed.values())
    return {'selected_policy': 'v69_aco_ridge' if approved else 'baseline_fallback', 'approved': approved, 'validation_gates': passed, 'nondegrading_delivered_topologies': n_nondegrading, 'topologies_with_route_changes': changed_networks, 'selection_source': 'validation ONLY; selected before holdout', 'warning': 'A passed empirical gate is not a probabilistic safety certificate for lifetime or hardware.'}

def train(folder):
    if (folder / 'holdout.json').exists() or (folder / 'seal_manifest.json').exists():
        raise RuntimeError('Sealed run exists; use a NEW output directory to start new training.')
    cfg = protocol()
    write_json(folder / 'protocol.json', cfg)
    m = fit_model(cfg['train_seeds'], cfg['ridge_penalty'])
    c = calibrate(m, cfg['calibration_seeds'], cfg['risk_alpha'])
    write_json(folder / 'model.json', m)
    write_json(folder / 'calibration.json', c)
    print(f"Train: {m['train_rows']} node rows / {m['train_topologies']} topologies, MAE={m['train_mae_mj']} mJ")
    print(f"Calibration: {c['topologies']} topology clusters, normalized upper q={c['normalized_upper_residual_q']}")

def validation(folder):
    if (folder / 'seal_manifest.json').exists():
        raise RuntimeError('This validation was sealed; use NEW output directory for a rerun.')
    cfg = read_json(folder / 'protocol.json')
    m = read_json(folder / 'model.json')
    c = read_json(folder / 'calibration.json')
    result = compare(cfg['validation_seeds'], m, c, cfg['rounds'])
    result['paired_ci'] = aggregate_confidence_intervals(result['rows'])
    selection = validation_selection(result, cfg['validation_gate'])
    write_json(folder / 'validation.json', result)
    write_json(folder / 'selection.json', selection)
    write_json(folder / 'seal_manifest.json', seal(folder))
    print('Validation:', {k: v for k, v in result.items() if k not in ('rows', 'paired_ci')})
    print('PRE-HOLDOUT SEALED POLICY:', selection['selected_policy'], 'gates:', selection['validation_gates'])

def holdout(folder):
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout already inspected; refuse overwrite; use NEW output directory.')
    verify_seal(folder)
    cfg = read_json(folder / 'protocol.json')
    m = read_json(folder / 'model.json')
    c = read_json(folder / 'calibration.json')
    selection = read_json(folder / 'selection.json')
    raw = compare(cfg['holdout_seeds'], m, c, cfg['rounds'])
    raw['paired_ci'] = aggregate_confidence_intervals(raw['rows'])
    raw['deployed_policy'] = selection['selected_policy']
    raw['deployed_avg_packets'] = raw['avg_v69_packets'] if selection['approved'] else raw['avg_base_packets']
    raw['deployed_avg_mj_packet'] = raw['avg_v69_mj_packet'] if selection['approved'] else raw['avg_base_mj_packet']
    raw['interpretation'] = 'Shadow V69 evaluated independently. Deployment is the preselected policy; if rejected, baseline numbers are not AI gains.'
    write_json(folder / 'holdout.json', raw)
    print('Holdout shadow:', {k: v for k, v in raw.items() if k not in ('rows', 'paired_ci')})
    print('Holdout 95% topology bootstrap:', raw['paired_ci'])

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--phase', choices=('train', 'validation', 'holdout', 'all'), default='all')
    p.add_argument('--out', type=pathlib.Path, default=pathlib.Path('outputs_v69'))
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
