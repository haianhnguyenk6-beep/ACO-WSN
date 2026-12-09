"""Preregister V73 -> validate -> SHA256-seal -> fresh holdout; immutable output.

No threshold adjustments after inspecting holdout are allowed. Runs from a
frozen V72 checkpoint, not retraining on validation or fault labels.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, shutil
from dataclasses import asdict
from pathlib import Path
import numpy as np
from v73_repair import RepairConfig
from v73_simulator import compare
from v73_faults import FAULT_MODES
from v70_stream import STREAM_SCENARIOS
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'outputs_v72'
SEALED = ('protocol.json', 'model.json', 'calibration.json', 'validation.json', 'selection.json')

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write(path, obj):
    p = Path(path)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf8')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))

def protocol():
    return {'version': 'V73', 'title': 'Fault-Tolerant Pareto ACO with Observed-Fault Topology Repair', 'source': 'V72 standalone synthetic WSN; frozen V69 energy Ridge model and V72 calibration', 'prior_v72_validation_seeds': list(range(8400, 8424)), 'prior_v72_holdout_seeds': list(range(8500, 8524)), 'v73_development_seeds': list(range(8800, 8804)), 'v73_validation_seeds': list(range(9000, 9024)), 'v73_holdout_seeds': list(range(9100, 9124)), 'rounds': 44, 'history_rows': 10, 'forecast_horizon': 5, 'fault_modes': list(FAULT_MODES), 'traffic_modes': list(STREAM_SCENARIOS), 'event_semantics': 'Failure observed at start of current round; route chosen before current traffic; permanent dead relay has zero battery', 'fault_node_selection': 'Exogenous seeded choice from initially influential relay nodes, identical for paired arms; policy sees only already failed nodes', 'baseline': 'V69 policy recomputed after each observed relay failure; NOT V69 frozen without rerouting', 'test_comparison': '24 independent physical topologies per split, one independent fault schedule per topology', 'repair_cfg': asdict(RepairConfig()), 'validation_gate': {'min_topologies_with_real_changes': 2, 'min_rounds_with_actual_changes': 3, 'min_fault_post_delivery_nondegrading_pairs': 17, 'min_fault_post_service_nondegrading_pairs': 17, 'min_mean_post_delivery_ratio': 1.0, 'max_mean_post_energy_ratio': 0.998, 'min_mean_alive_ratio': 1.0, 'min_mean_post_connected_ratio': 1.0}, 'limitations': ['Only synthetic 5x5 nodes, fixed radio graph and exogenous permanent failures', 'Graph disconnection cannot be repaired by routing; no hardware/PHY/MAC tests', 'V69 prediction calibration pre-dates distribution shifts and faults', 'Pareto fragility proxy uses a fixed routed tree without reactive second failure', 'No statistical guarantee of packet delivery or real-world lifetime', 'Same model family as previous versions; fresh topology seeds are not a new physical system']}

def check_splits(cfg):
    pairs = [(k, set(cfg[k])) for k in cfg if k.endswith('_seeds')]
    for k, s in pairs:
        if len(s) != len(cfg[k]):
            raise ValueError('Duplicate topology in ' + k)
    for idx, (k, s) in enumerate(pairs):
        for other, o in pairs[idx + 1:]:
            if s & o:
                raise ValueError('Reused topology across ' + k + ' and ' + other)
    return True

def ci(rows, seed=73137, draws=4000):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    index = rng.integers(0, len(rows), size=(draws, len(rows)))
    out = {}
    for col in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'alive_end', 'mean_post_connected', 'restored_sources_at_events'):
        vals = np.asarray([r['v73_' + col] - r['v69_' + col] for r in rows], float)
        est = vals[index].mean(axis=1)
        out[col] = {'mean_v73_minus_v69': round(float(vals.mean()), 8), '95pct_topology_bootstrap': [round(float(np.quantile(est, 0.025)), 8), round(float(np.quantile(est, 0.975)), 8)]}
    return out

def select(v, gate):
    pairs = v['fault_topologies']
    assert pairs > 0
    rules = {'nontrivial_change_vs_v69': v['topologies_with_changes'] >= gate['min_topologies_with_real_changes'] and v['true_policy_changes'] >= gate['min_rounds_with_actual_changes'], 'paired_packet_guard': v['fault_post_delivery_nonworse_pairs'] >= gate['min_fault_post_delivery_nondegrading_pairs'], 'paired_service_guard': v['fault_service_nonworse_pairs'] >= gate['min_fault_post_service_nondegrading_pairs'], 'average_packet_guard': v['avg_fault_v73_post_delivered'] >= v['avg_fault_v69_post_delivered'] * gate['min_mean_post_delivery_ratio'], 'average_energy_gain': v['avg_fault_v73_post_mj_packet'] <= v['avg_fault_v69_post_mj_packet'] * gate['max_mean_post_energy_ratio'], 'remaining_sensor_guard': v['avg_fault_v73_alive_end'] >= v['avg_fault_v69_alive_end'] * gate['min_mean_alive_ratio'], 'physical_connectivity_guard': v['avg_fault_v73_mean_post_connected'] >= v['avg_fault_v69_mean_post_connected'] * gate['min_mean_post_connected_ratio']}
    approved = all(rules.values())
    return {'approved': approved, 'selected_policy': 'v73_dynamic_repair' if approved else 'v69_reactive_fallback', 'checks': rules, 'source': 'Locked V73 validation only, before holdout', 'warning': 'A validation gate is a simulation decision rule, not a field safety certification'}

def seal(folder):
    return {'version': 'V73', 'sha256': {name: sha(folder / name) for name in SEALED}, 'purpose': 'Integrity of frozen protocol/model, validation, and policy decision prior to opening holdout'}

def verify_seal(folder):
    rec = read(folder / 'seal_manifest.json')
    if rec.get('version') != 'V73' or set(rec.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V73 seal inventory')
    for name in SEALED:
        if sha(folder / name) != rec['sha256'][name]:
            raise ValueError('V73 seal mismatch: ' + name)
    return True

def freeze(folder):
    if folder.exists():
        raise RuntimeError('Output exists; always create a fresh experiment folder')
    from v72_benchmark import verify_seal as verify72
    verify72(SOURCE)
    cfg = protocol()
    check_splits(cfg)
    cfg['source_v72_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    cfg['source_v72_model_sha256'] = sha(SOURCE / 'model.json')
    cfg['source_v72_calibration_sha256'] = sha(SOURCE / 'calibration.json')
    folder.mkdir(parents=True, exist_ok=False)
    write(folder / 'protocol.json', cfg)
    for name in ('model.json', 'calibration.json'):
        shutil.copy2(SOURCE / name, folder / name)
    print('V73 frozen protocol and inherited checkpoint')

def run_group(folder, cfg, group):
    return compare(cfg[f'v73_{group}_seeds'], read(folder / 'model.json'), read(folder / 'calibration.json'), rounds=cfg['rounds'], repair_cfg=RepairConfig(**cfg['repair_cfg']))

def validate(folder):
    if (folder / 'seal_manifest.json').exists() or (folder / 'validation.json').exists():
        raise RuntimeError('Validation already evaluated or sealed; do not overwrite')
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    if sha(folder / 'model.json') != cfg['source_v72_model_sha256'] or sha(folder / 'calibration.json') != cfg['source_v72_calibration_sha256']:
        raise ValueError('Changed inherited model or calibration')
    val = run_group(folder, cfg, 'validation')
    val['fault_only_paired_ci'] = ci([r for r in val['rows'] if r['fault_count'] > 0], seed=73331)
    choice = select(val, cfg['validation_gate'])
    write(folder / 'validation.json', val)
    write(folder / 'selection.json', choice)
    write(folder / 'seal_manifest.json', seal(folder))
    print('V73 validation summary:', {k: v for k, v in val.items() if k not in ('rows', 'fault_only_paired_ci')})
    print('Locked selection before holdout:', choice)

def holdout(folder):
    if (folder / 'holdout.json').exists():
        raise RuntimeError('Holdout exists; cannot be overwritten')
    verify_seal(folder)
    cfg = read(folder / 'protocol.json')
    check_splits(cfg)
    choice = read(folder / 'selection.json')
    res = run_group(folder, cfg, 'holdout')
    res['fault_only_paired_ci'] = ci([r for r in res['rows'] if r['fault_count'] > 0], seed=73332)
    res['deployed_policy'] = choice['selected_policy']
    for metric in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'alive_end'):
        res['deployed_avg_fault_' + metric] = res['avg_fault_v73_' + metric] if choice['approved'] else res['avg_fault_v69_' + metric]
    res['warning'] = 'V73 shadow is NOT deployed if validation gate rejected V73'
    write(folder / 'holdout.json', res)
    for phase in ('validation', 'holdout'):
        experiment = read(folder / f'{phase}.json')
        path = folder / f'{phase}_pairs.csv'
        with path.open('w', newline='', encoding='utf8') as f:
            writer = csv.DictWriter(f, fieldnames=list(experiment['rows'][0]))
            writer.writeheader()
            writer.writerows(experiment['rows'])
    print('V73 HOLDOUT summary:', {k: v for k, v in res.items() if k not in ('rows', 'fault_only_paired_ci')})
    print('Paired bootstrap 95% CI, fault topologies:', res['fault_only_paired_ci'])

def main():
    parser = argparse.ArgumentParser(description='V73 sealed fault-resilience experiment')
    parser.add_argument('--phase', choices=['freeze', 'validation', 'holdout', 'all'], default='all')
    parser.add_argument('--out', type=Path, default=ROOT / 'outputs_v73')
    args = parser.parse_args()
    if args.phase in ('freeze', 'all'):
        freeze(args.out)
    if args.phase in ('validation', 'all'):
        validate(args.out)
    if args.phase in ('holdout', 'all'):
        holdout(args.out)
if __name__ == '__main__':
    main()
