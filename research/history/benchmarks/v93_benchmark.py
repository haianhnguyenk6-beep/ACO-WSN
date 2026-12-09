"""V93: preregistered coverage-aware routing experiment with sealed validation.

All policy comparisons receive identical exogenous traffic and failures per seed.
A coverage disc model is a surrogate for area sensing, NOT observed hardware QoS.
"""
from __future__ import annotations
import argparse, csv, statistics, shutil, hashlib, json
from pathlib import Path
from dataclasses import asdict
import numpy as np
from v92_benchmark import ROOT, read, write, sha, verify_seal as verify_source_seal, plan, check_splits as _v92_splits, SIZES, LOAD_REGIMES
from v92_benchmark import config as v92_config
from v93_simulator import simulate
from v93_coverage import CoverageConfig
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
from v82_benchmark import _wilson_upper
SOURCE = ROOT / 'outputs_v92'
RISK_NAMES = tuple((f'source_v{i}_risk.json' for i in range(84, 93)))
CHECKPOINT = ('protocol.json', 'model.json', 'calibration.json') + RISK_NAMES
CALIB_FILES = CHECKPOINT + ('calibration_pairs.csv', 'calibration_risk.json')
SEALED = CALIB_FILES + ('calibration_manifest.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v92': 'v92_density_shadow', 'v93': 'v93_coverage_shadow'}
METRICS = ('post_attempted', 'post_delivered', 'post_mj_packet', 'post_service_rounds_60', 'post_service_rounds_75', 'post_service_rounds_90', 'post_service_auc', 'mean_post_connected', 'sink_neighbor_alive_mean', 'mean_post_sensing_coverage', 'mean_post_connected_coverage', 'post_rounds_connected_coverage_75', 'post_rounds_sensing_coverage_75', 'post_joint_service_coverage_75', 'first_three_joint_collapse_round', 'initial_geometry_coverage')

def protocol():
    prev = read(SOURCE / 'protocol.json')
    historical = sorted(set(prev['historical_seeds'] + prev['development_seeds'] + [c['seed'] for key in ('risk_calibration_cases', 'validation_cases', 'holdout_cases') for c in prev[key]]))
    return {'version': 'V93', 'title': 'Coverage-Aware ACO & Traffic-Adaptive Network Lifetime Optimization', 'source': 'Frozen V92 model, calibration and risks; synthetic radius-0.82 disc footprint on 41x41 fixed-area grid', 'historical_seeds': historical, 'development_seeds': list(range(20100, 20108)), 'risk_calibration_cases': plan(20200, 3), 'validation_cases': plan(21000, 4), 'holdout_cases': plan(21800, 6), 'rounds': 44, 'sides': list(SIZES), 'load_regimes': list(LOAD_REGIMES), 'area_side': 4.0, 'radio_range': 1.54, 'sensing_radius': 0.82, 'coverage_grid_resolution': 41, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v93_cfg': asdict(CoverageConfig()), 'gate': {'min_route_changes': 8, 'min_changed_topologies': 4, 'min_paired_service_fraction': 0.8, 'min_paired_delivery_fraction': 0.8, 'min_paired_connected_coverage_fraction': 0.8, 'min_per_cell_coverage_fraction': 0.65, 'min_mean_joint_service_gain': 0.1, 'min_mean_connected_coverage_gain': 0.0001, 'min_mean_delivery_gain': 0.0, 'max_mean_energy_ratio': 1.0, 'min_mean_service_gain': 0.0, 'min_connectivity_ratio': 0.995}, 'caveat': 'Area coverage is grid-cell binary disc geometry; service lifetime is finite 44-round threshold count, not physical network lifetime.'}

def check_splits(p):
    prev = {'historical_seeds': p['historical_seeds'], 'development_seeds': p['development_seeds'], 'risk_calibration_cases': p['risk_calibration_cases'], 'validation_cases': p['validation_cases'], 'holdout_cases': p['holdout_cases']}
    return _v92_splits(prev)

def source_risks(out):
    return [read(Path(out) / name) for name in RISK_NAMES]

def config(p, risk=None):
    cfg = dict(p['v93_cfg'])
    factor = risk['risk_scale'] if risk else 1.0
    cfg['max_relative_pressure_growth'] *= factor
    cfg['max_cv_growth'] *= factor
    cfg['max_critical_relay_load_growth'] *= factor
    cfg['max_projected_connected_coverage_loss'] *= factor
    return CoverageConfig(**cfg)

def simulate_arm(case, arm, m, c, p, rs, r93=None):
    i = case['seed'] % 20
    traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
    fault = FAULT_MODES[i % len(FAULT_MODES)]
    cfg = None
    if arm == 'v92_density_shadow':
        cfg = v92_config(read(SOURCE / 'protocol.json'), rs[8])
    elif arm == 'v93_coverage_shadow':
        cfg = config(p, r93)
    return simulate(case['seed'], traffic, fault, arm, m, c, p['rounds'], cfg, conditional_calibration=rs[0], candidate_calibration=rs[1], service_gain_calibration=rs[2], multihorizon_calibration=rs[3], energy_service_calibration=rs[4], service_first_calibration=rs[5], lifetime_calibration=rs[6], side=case['side'], load_regime=case['load_regime'])

def evaluate(cases, m, c, p, rs, r93=None):
    rows = []
    for case in cases:
        outs = {key: simulate_arm(case, arm, m, c, p, rs, r93) for key, arm in ARMS.items()}
        if len({tuple((z['attempted'] for z in x['trace'])) for x in outs.values()}) != 1:
            raise AssertionError('Exogenous attempt pairing failure')
        if len({tuple(((e['round'], tuple(e['failed_nodes'])) for e in x['fault_events'])) for x in outs.values()}) != 1:
            raise AssertionError('Exogenous failure pairing failure')
        row = {'seed': case['seed'], 'side': case['side'], 'nodes': case['side'] ** 2, 'load_regime': case['load_regime'], 'fault_count': outs['v69']['fault_count'], 'traffic': outs['v69']['traffic'], 'fault_mode': outs['v69']['fault_mode']}
        for arm, x in outs.items():
            for metric in METRICS:
                row[f'{arm}_{metric}'] = x[metric]
            row[f'{arm}_accepted_rounds'] = x['accepted_rounds']
            row[f'{arm}_changed_parent_nodes'] = x['changed_parent_nodes']
        rows.append(row)
    faults = [r for r in rows if r['fault_count'] > 0]

    def summary(group):
        result = {'count': len(group), 'changes': sum((r['v93_accepted_rounds'] for r in group)), 'changed_topologies': sum((r['v93_accepted_rounds'] > 0 for r in group))}
        for key in METRICS:
            for arm in ARMS:
                result[f'avg_{arm}_{key}'] = round(statistics.mean((r[f'{arm}_{key}'] for r in group)), 7) if group else 0.0
        for label, metric in [('service', 'post_service_rounds_75'), ('delivery', 'post_delivered'), ('coverage', 'mean_post_connected_coverage'), ('joint', 'post_joint_service_coverage_75')]:
            result[f'{label}_nondegrade'] = sum((r[f'v93_{metric}'] >= r[f'v69_{metric}'] - 1e-08 for r in group))
        return result
    return {'topologies': len(rows), 'fault_topologies': len(faults), 'true_policy_changes': sum((r['v93_accepted_rounds'] for r in rows)), 'changed_topologies': sum((r['v93_accepted_rounds'] > 0 for r in rows)), 'fault_summary': summary(faults), 'strata': {str(s): summary([r for r in faults if r['side'] == s]) for s in SIZES}, 'cells': {f'{s}_{regime}': summary([r for r in faults if r['side'] == s and r['load_regime'] == regime]) for s in SIZES for regime in LOAD_REGIMES}, 'rows': rows}

def fit_risk(cal):
    fault = [r for r in cal['rows'] if r['fault_count'] > 0]
    harms = sum((r['v93_post_delivered'] < r['v69_post_delivered'] or r['v93_post_joint_service_coverage_75'] < r['v69_post_joint_service_coverage_75'] or r['v93_mean_post_connected_coverage'] < r['v69_mean_post_connected_coverage'] - 1e-07 for r in fault))
    bound = _wilson_upper(harms, len(fault))
    return {'version': 'V93', 'calibration_topologies': cal['topologies'], 'fault_topologies': len(fault), 'harm_topologies': harms, 'wilson_upper': round(bound, 7), 'risk_scale': round(max(0.6, 1.0 - 0.25 * bound), 7), 'method': 'Heuristic risk shrinkage from independent paired fault cases; no probabilistic certification'}

def bootstrap(rows, seed=93021, draws=2500):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    ids = rng.integers(0, len(rows), (draws, len(rows)))
    out = {}
    for m in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'mean_post_connected_coverage', 'post_joint_service_coverage_75'):
        for arm in ('v92', 'v93'):
            diff = np.array([r[f'{arm}_{m}'] - r[f'v69_{m}'] for r in rows])
            means = diff[ids].mean(axis=1)
            out[f'{arm}_minus_v69_{m}'] = {'mean': round(float(diff.mean()), 7), 'ci95': [round(float(np.quantile(means, q)), 7) for q in (0.025, 0.975)]}
    return out

def select(val, gate):
    f = val['fault_summary']

    def delta(metric):
        return f[f'avg_v93_{metric}'] - f[f'avg_v69_{metric}']
    ratio = lambda a, b: a / max(1e-12, b)
    checks = {'nontrivial': val['true_policy_changes'] >= gate['min_route_changes'] and val['changed_topologies'] >= gate['min_changed_topologies'], 'paired_service': f['service_nondegrade'] >= gate['min_paired_service_fraction'] * f['count'], 'paired_delivery': f['delivery_nondegrade'] >= gate['min_paired_delivery_fraction'] * f['count'], 'paired_coverage': f['coverage_nondegrade'] >= gate['min_paired_connected_coverage_fraction'] * f['count'], 'coverage_each_cell': all((x['coverage_nondegrade'] >= gate['min_per_cell_coverage_fraction'] * x['count'] for x in val['cells'].values())), 'joint_service_gain': delta('post_joint_service_coverage_75') >= gate['min_mean_joint_service_gain'], 'mean_coverage_gain': delta('mean_post_connected_coverage') >= gate['min_mean_connected_coverage_gain'], 'mean_delivery': delta('post_delivered') >= gate['min_mean_delivery_gain'], 'mean_energy': ratio(f['avg_v93_post_mj_packet'], f['avg_v69_post_mj_packet']) <= gate['max_mean_energy_ratio'], 'mean_service': delta('post_service_rounds_75') >= gate['min_mean_service_gain'], 'connectivity': ratio(f['avg_v93_mean_post_connected'], f['avg_v69_mean_post_connected']) >= gate['min_connectivity_ratio']}
    approved = all(checks.values())
    return {'approved': approved, 'checks': checks, 'selected_policy': 'v93_coverage' if approved else 'v90_previous_in_domain_only', 'stage': 'Frozen before independent holdout', 'explanation': 'V90 historical 5x5 selection cannot establish coverage-aware, fixed-area multi-density validation.'}

def _verify_checkpoint(out):
    out = Path(out)
    p = read(out / 'protocol.json')
    check_splits(p)
    verify_source_seal(SOURCE)
    if p.get('v92_seal_sha256') != sha(SOURCE / 'seal_manifest.json'):
        raise ValueError('V92 source seal changed')
    for name in CHECKPOINT[1:]:
        if p['frozen_sha256'][name] != sha(out / name):
            raise ValueError('Checkpoint changed: ' + name)
    return True

def _verify_calibration(out):
    out = Path(out)
    _verify_checkpoint(out)
    d = read(out / 'calibration_manifest.json')
    if set(d['sha256']) != set(CALIB_FILES):
        raise ValueError('Calibration manifest incomplete')
    for name in CALIB_FILES:
        if sha(out / name) != d['sha256'][name]:
            raise ValueError('Calibration changed: ' + name)
    return True

def verify_seal(out):
    out = Path(out)
    seal = read(out / 'seal_manifest.json')
    if seal.get('version') != 'V93' or set(seal.get('sha256', {})) != set(SEALED):
        raise ValueError('Bad V93 seal')
    for name in SEALED:
        if sha(out / name) != seal['sha256'][name]:
            raise ValueError('Seal changed: ' + name)
    return _verify_calibration(out)

def freeze(out):
    out = Path(out)
    if out.exists():
        raise RuntimeError('Destination already exists')
    verify_source_seal(SOURCE)
    p = protocol()
    check_splits(p)
    p['v92_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    out.mkdir(parents=True)
    p['frozen_sha256'] = {}
    for name in CHECKPOINT[1:]:
        source = SOURCE / ('calibration_risk.json' if name == 'source_v92_risk.json' else name)
        shutil.copy2(source, out / name)
        p['frozen_sha256'][name] = sha(out / name)
    write(out / 'protocol.json', p)
    print('V93 frozen', flush=True)

def calibrate(out):
    out = Path(out)
    if (out / 'calibration_manifest.json').exists() or (out / 'validation.json').exists():
        raise RuntimeError('Calibration sealed or validation started')
    _verify_checkpoint(out)
    p = read(out / 'protocol.json')
    cal = evaluate(p['risk_calibration_cases'], read(out / 'model.json'), read(out / 'calibration.json'), p, source_risks(out))
    write_csv(out / 'calibration_pairs.csv', cal['rows'])
    write(out / 'calibration_risk.json', fit_risk(cal))
    write(out / 'calibration_manifest.json', {'version': 'V93', 'sha256': {name: sha(out / name) for name in CALIB_FILES}})
    print('V93 calibrated', read(out / 'calibration_risk.json'), flush=True)

def validate(out):
    out = Path(out)
    if (out / 'validation.json').exists() or (out / 'seal_manifest.json').exists():
        raise RuntimeError('Validation sealed')
    _verify_calibration(out)
    p = read(out / 'protocol.json')
    v = evaluate(p['validation_cases'], read(out / 'model.json'), read(out / 'calibration.json'), p, source_risks(out), read(out / 'calibration_risk.json'))
    v['bootstrap'] = bootstrap([r for r in v['rows'] if r['fault_count'] > 0], 93022)
    write(out / 'validation.json', v)
    write(out / 'selection.json', select(v, p['gate']))
    write(out / 'seal_manifest.json', {'version': 'V93', 'sha256': {name: sha(out / name) for name in SEALED}})
    print('V93 validation', v['topologies'], v['true_policy_changes'], read(out / 'selection.json'), flush=True)

def holdout(out):
    out = Path(out)
    if (out / 'holdout.json').exists():
        raise RuntimeError('Holdout already exists')
    verify_seal(out)
    p = read(out / 'protocol.json')
    h = evaluate(p['holdout_cases'], read(out / 'model.json'), read(out / 'calibration.json'), p, source_risks(out), read(out / 'calibration_risk.json'))
    h['bootstrap'] = bootstrap([r for r in h['rows'] if r['fault_count'] > 0], 93023)
    h['cell_bootstrap'] = {f'{s}_{regime}': bootstrap([r for r in h['rows'] if r['side'] == s and r['load_regime'] == regime and (r['fault_count'] > 0)], 93024 + s * 10 + i, 1500) for s in SIZES for i, regime in enumerate(LOAD_REGIMES)}
    h['deployed_policy'] = read(out / 'selection.json')['selected_policy']
    h['note'] = 'Independent frozen-policy holdout; coverage disc surrogate, not a wireless field result.'
    write(out / 'holdout.json', h)
    for phase in ('validation', 'holdout'):
        write_csv(out / (phase + '_pairs.csv'), read(out / (phase + '.json'))['rows'])
    print('V93 holdout', h['topologies'], h['true_policy_changes'], flush=True)

def write_csv(out, rows):
    with Path(out).open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--phase', choices=('all', 'freeze', 'calibration', 'validation', 'holdout'), default='all')
    ap.add_argument('--out', type=Path, default=ROOT / 'outputs_v93')
    a = ap.parse_args()
    if a.phase in ('all', 'freeze'):
        freeze(a.out)
    if a.phase in ('all', 'calibration'):
        calibrate(a.out)
    if a.phase in ('all', 'validation'):
        validate(a.out)
    if a.phase in ('all', 'holdout'):
        holdout(a.out)
if __name__ == '__main__':
    main()
