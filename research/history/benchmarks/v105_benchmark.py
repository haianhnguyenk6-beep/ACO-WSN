"""V101 preregistered paired evaluation: independent calibration, validation, holdout.

A distinct 0.004 mJ/sensing-awake-round cost is charged to ALL arms; this
cannot be compared numerically with the old V93 simulation physics. Sleeping
sensor demand remains in the offered denominator, preventing fake efficiency.
"""
from __future__ import annotations
import argparse, csv, statistics, shutil, hashlib, json
from pathlib import Path
from dataclasses import asdict
import numpy as np
from v93_benchmark import ROOT, read, write, sha, plan, SIZES, LOAD_REGIMES
from v93_benchmark import config as v93_config, check_splits as v93_splits
from v105_simulator import simulate
from v105_joint_aco import V105Config
from v94_activation import SENSING_COST_MJ
from v102_benchmark import verify_seal as verify_source_seal, config as v102_config
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
from v82_benchmark import _wilson_upper
SOURCE = ROOT / 'outputs_v102'
RISK_NAMES = tuple((f'source_v{i}_risk.json' for i in range(84, 103)))
CHECKPOINT = ('protocol.json', 'model.json', 'calibration.json') + RISK_NAMES
CALIB_FILES = CHECKPOINT + ('calibration_pairs.csv', 'calibration_risk.json')
SEALED = CALIB_FILES + ('calibration_manifest.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v102': 'v102_robust_qos_shadow', 'v105': 'v105_joint_shadow'}
METRICS = ('post_attempted', 'post_delivered', 'post_mj_packet', 'post_energy_mj', 'post_service_rounds_60', 'post_service_rounds_75', 'post_service_rounds_90', 'post_service_auc', 'mean_post_connected', 'mean_post_sensing_coverage', 'mean_post_connected_coverage', 'post_joint_service_coverage_75', 'post_rounds_connected_coverage_75', 'awake_sensor_rounds', 'sleep_sensor_rounds', 'withheld_offered_packets', 'post_withheld_offered_packets', 'initial_geometry_coverage', 'v95_wake_interventions', 'v96_early_wake_rounds', 'v96_uncertainty_wakes', 'v96_feedback_guard_rejects', 'v97_predictive_wakes', 'v97_qos_guard_rounds', 'v98_arbiter_wakes', 'v98_arbiter_rounds', 'v98_duty_proposals', 'v99_energy_budget_admits', 'v99_energy_budget_rejects', 'v99_energy_budget_expected_saving_mj', 'v100_joint_route_accepts', 'v100_joint_candidate_evals', 'v101_safe_route_accepts', 'v101_route_vetos', 'v101_candidate_evals', 'v101_duty_veto_rounds', 'v101_awake_only_guards', 'v102_stress_vetoes', 'v102_early_wake_events', 'v102_stress_accepted', 'v105_route_vetoes', 'v105_routes_admitted', 'v105_qos_awake_rounds', 'v105_additional_wakes')

def protocol():
    prev = read(SOURCE / 'protocol.json')
    historical = sorted(set(prev['historical_seeds'] + prev['development_seeds'] + [c['seed'] for key in ('risk_calibration_cases', 'validation_cases', 'holdout_cases') for c in prev[key]]))
    return {'version': 'V105', 'title': 'V105 Multi-Horizon Energy Reserve and QoS-Preserving Joint Sensor ACO', 'source': 'Frozen V102 checkpoint, V69 fixed comparator; independent causal wake logging + multi-stress route/coverage veto', 'historical_seeds': historical, 'development_seeds': list(range(40250, 40258)), 'risk_calibration_cases': plan(40400, 3), 'validation_cases': plan(40700, 4), 'holdout_cases': plan(41100, 6), 'rounds': 44, 'sides': list(SIZES), 'load_regimes': list(LOAD_REGIMES), 'area_side': 4.0, 'radio_radius': 1.54, 'sensing_radius': 0.82, 'sensing_grid_resolution': 41, 'sensing_awake_cost_mj': SENSING_COST_MJ, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v105_cfg': asdict(V105Config()), 'gate': {'min_sleep_sensor_rounds': 6, 'min_nontrivial_sleep_topologies': 2, 'min_wake_interventions': 5, 'min_early_wake_rounds': 4, 'min_paired_delivered_nonloss': 0.85, 'min_paired_joint_service_nonloss': 0.8, 'min_paired_connected_coverage_nonloss': 0.85, 'min_per_cell_coverage_fraction': 0.65, 'max_mean_connected_coverage_loss': 0.002, 'min_mean_delivered_gain': 0.0, 'min_mean_joint_service_gain': 0.0, 'min_mean_service75_gain': 0.0, 'max_post_energy_per_packet_ratio': 1.0, 'max_mean_post_total_energy_ratio': 1.0, 'max_mean_suppression_fraction': 0.012, 'min_actual_route_changes': 3}, 'caveat': 'V105 robust ACO guard is a causal energy/coverage surrogate; withheld offers remain unmet demand. Synthetic only, no hardware or real QoS guarantee.'}

def check_splits(p):
    prev = {'historical_seeds': p['historical_seeds'], 'development_seeds': p['development_seeds'], 'risk_calibration_cases': p['risk_calibration_cases'], 'validation_cases': p['validation_cases'], 'holdout_cases': p['holdout_cases']}
    return v93_splits(prev)

def source_risks(out):
    return [read(Path(out) / name) for name in RISK_NAMES]

def config(p, risk=None):
    cfg = dict(p['v105_cfg'])
    scale = risk['risk_scale'] if risk else 1.0
    cfg['min_connected_coverage_fraction'] = max(cfg['min_connected_coverage_fraction'], cfg['strict_connected_coverage_fraction'])
    cfg['max_sleep_fraction'] *= scale
    cfg['max_predicted_suppression'] *= scale
    cfg['max_projected_connected_coverage_loss'] *= scale
    cfg['max_relative_pressure_growth'] *= scale
    cfg['max_cv_growth'] *= scale
    cfg['max_critical_relay_load_growth'] *= scale
    return V105Config(**cfg)

def simulate_arm(case, arm, m, c, p, rs, risk=None):
    i = case['seed'] % 20
    traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
    fault = FAULT_MODES[i % len(FAULT_MODES)]
    cfg = v102_config(read(SOURCE / 'protocol.json'), rs[18]) if arm == 'v102_robust_qos_shadow' else config(p, risk) if arm == 'v105_joint_shadow' else None
    return simulate(case['seed'], traffic, fault, arm, m, c, p['rounds'], cfg, conditional_calibration=rs[0], candidate_calibration=rs[1], service_gain_calibration=rs[2], multihorizon_calibration=rs[3], energy_service_calibration=rs[4], service_first_calibration=rs[5], lifetime_calibration=rs[6], side=case['side'], load_regime=case['load_regime'])

def evaluate(cases, m, c, p, rs, r94=None):
    rows = []
    for case in cases:
        outs = {key: simulate_arm(case, arm, m, c, p, rs, r94) for key, arm in ARMS.items()}
        if len({tuple((x['attempted'] for x in z['trace'])) for z in outs.values()}) != 1:
            raise AssertionError('Unpaired offered traffic')
        if len({tuple(((e['round'], tuple(e['failed_nodes'])) for e in z['fault_events'])) for z in outs.values()}) != 1:
            raise AssertionError('Unpaired faults')
        row = {'seed': case['seed'], 'side': case['side'], 'nodes': case['side'] ** 2, 'load_regime': case['load_regime'], 'fault_count': outs['v69']['fault_count'], 'traffic': outs['v69']['traffic'], 'fault_mode': outs['v69']['fault_mode']}
        for arm, z in outs.items():
            for metric in METRICS:
                row[f'{arm}_{metric}'] = z[metric]
            row[f'{arm}_accepted_rounds'] = z['accepted_rounds']
            row[f'{arm}_changed_parent_nodes'] = z['changed_parent_nodes']
        rows.append(row)
    faults = [r for r in rows if r['fault_count'] > 0]

    def group(group):
        out = {'count': len(group), 'route_changes': sum((r['v105_accepted_rounds'] for r in group)), 'sleep_rounds': sum((r['v105_sleep_sensor_rounds'] for r in group)), 'sleep_topologies': sum((r['v105_sleep_sensor_rounds'] > 0 for r in group))}
        for metric in METRICS:
            for arm in ARMS:
                out[f'avg_{arm}_{metric}'] = round(statistics.mean((r[f'{arm}_{metric}'] for r in group)), 7) if group else 0.0
        for label, metric in (('delivery', 'post_delivered'), ('joint', 'post_joint_service_coverage_75'), ('coverage', 'mean_post_connected_coverage')):
            out[f'{label}_nondegrade'] = sum((r[f'v105_{metric}'] >= r[f'v69_{metric}'] - 1e-07 for r in group))
        out['offered_suppression_fraction'] = round(sum((r['v105_post_withheld_offered_packets'] for r in group)) / max(1, sum((r['v69_post_attempted'] for r in group))), 7)
        return out
    return {'topologies': len(rows), 'fault_topologies': len(faults), 'true_route_changes': sum((r['v105_accepted_rounds'] for r in rows)), 'sensor_sleep_rounds': sum((r['v105_sleep_sensor_rounds'] for r in rows)), 'sleep_topologies': sum((r['v105_sleep_sensor_rounds'] > 0 for r in rows)), 'early_wake_rounds': sum((r['v105_v96_early_wake_rounds'] for r in rows)), 'wake_interventions': sum((r['v105_v95_wake_interventions'] for r in rows)), 'fault_summary': group(faults), 'strata': {str(s): group([r for r in faults if r['side'] == s]) for s in SIZES}, 'cells': {f'{s}_{regime}': group([r for r in faults if r['side'] == s and r['load_regime'] == regime]) for s in SIZES for regime in LOAD_REGIMES}, 'rows': rows}

def fit_risk(cal):
    fault = [r for r in cal['rows'] if r['fault_count'] > 0]
    harms = sum((r['v105_post_delivered'] < r['v69_post_delivered'] or r['v105_post_joint_service_coverage_75'] < r['v69_post_joint_service_coverage_75'] or r['v105_mean_post_connected_coverage'] < r['v69_mean_post_connected_coverage'] - 0.005 for r in fault))
    bound = _wilson_upper(harms, len(fault))
    return {'version': 'V105', 'calibration_topologies': cal['topologies'], 'fault_topologies': len(fault), 'harm_topologies': harms, 'wilson_upper': round(bound, 7), 'risk_scale': round(max(0.6, 1.0 - 0.2 * bound), 7), 'method': 'Independent heuristic risk shrinkage; not statistical safety certification'}

def bootstrap(rows, seed=105012, draws=2400):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(rows), (draws, len(rows)))
    out = {}
    for metric in ('post_delivered', 'post_mj_packet', 'post_energy_mj', 'post_service_rounds_75', 'mean_post_sensing_coverage', 'mean_post_connected_coverage', 'post_joint_service_coverage_75', 'post_withheld_offered_packets'):
        for arm in ('v102', 'v105'):
            diffs = np.array([r[f'{arm}_{metric}'] - r[f'v69_{metric}'] for r in rows], float)
            means = diffs[idx].mean(axis=1)
            out[f'{arm}_minus_v69_{metric}'] = {'mean': round(float(diffs.mean()), 7), 'ci95': [round(float(np.quantile(means, q)), 7) for q in (0.025, 0.975)]}
    return out

def select(val, gate):
    f = val['fault_summary']
    n = f['count']
    delta = lambda k: f[f'avg_v105_{k}'] - f[f'avg_v69_{k}']
    ratio = lambda k: f[f'avg_v105_{k}'] / max(1e-12, f[f'avg_v69_{k}'])
    checks = {'real_joint_route_updates': val['true_route_changes'] >= gate['min_actual_route_changes'], 'observed_feedback_wakes': val['wake_interventions'] >= gate['min_wake_interventions'], 'early_reactivation': val['early_wake_rounds'] >= gate['min_early_wake_rounds'], 'nontrivial_activation': val['sensor_sleep_rounds'] >= gate['min_sleep_sensor_rounds'] and val['sleep_topologies'] >= gate['min_nontrivial_sleep_topologies'], 'paired_delivery': f['delivery_nondegrade'] >= n * gate['min_paired_delivered_nonloss'], 'paired_joint_service': f['joint_nondegrade'] >= n * gate['min_paired_joint_service_nonloss'], 'paired_connected_coverage': f['coverage_nondegrade'] >= n * gate['min_paired_connected_coverage_nonloss'], 'coverage_each_cell': all((x['coverage_nondegrade'] >= x['count'] * gate['min_per_cell_coverage_fraction'] for x in val['cells'].values())), 'mean_connected_coverage': delta('mean_post_connected_coverage') >= -gate['max_mean_connected_coverage_loss'], 'mean_delivered': delta('post_delivered') >= gate['min_mean_delivered_gain'], 'joint_service': delta('post_joint_service_coverage_75') >= gate['min_mean_joint_service_gain'], 'mean_service75': delta('post_service_rounds_75') >= gate['min_mean_service75_gain'], 'energy_per_packet': ratio('post_mj_packet') <= gate['max_post_energy_per_packet_ratio'], 'total_energy': ratio('post_energy_mj') <= gate['max_mean_post_total_energy_ratio'], 'offered_suppression': f['offered_suppression_fraction'] <= gate['max_mean_suppression_fraction']}
    approved = all(checks.values())
    return {'approved': approved, 'checks': checks, 'selected_policy': 'v105_joint_energy_reserve' if approved else 'v69_all_awake_reference_cross_density', 'stage': 'Locked before holdout', 'explanation': 'V105 is a synthetic shadow study, no hardware certification; frozen gate is evaluated before holdout.'}

def _verify_checkpoint(out):
    out = Path(out)
    p = read(out / 'protocol.json')
    check_splits(p)
    verify_source_seal(SOURCE)
    if p.get('v102_seal_sha256') != sha(SOURCE / 'seal_manifest.json'):
        raise ValueError('V101 source seal changed')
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
    if seal.get('version') != 'V105' or set(seal.get('sha256', {})) != set(SEALED):
        raise ValueError('Bad V101 seal')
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
    p['v102_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    out.mkdir(parents=True)
    p['frozen_sha256'] = {}
    for name in CHECKPOINT[1:]:
        source = SOURCE / ('calibration_risk.json' if name == 'source_v102_risk.json' else name)
        shutil.copy2(source, out / name)
        p['frozen_sha256'][name] = sha(out / name)
    write(out / 'protocol.json', p)
    print('V105 freeze', flush=True)

def calibrate(out):
    out = Path(out)
    if (out / 'calibration_manifest.json').exists() or (out / 'validation.json').exists():
        raise RuntimeError('Calibration already sealed')
    _verify_checkpoint(out)
    p = read(out / 'protocol.json')
    cal = evaluate(p['risk_calibration_cases'], read(out / 'model.json'), read(out / 'calibration.json'), p, source_risks(out))
    write_csv(out / 'calibration_pairs.csv', cal['rows'])
    write(out / 'calibration_risk.json', fit_risk(cal))
    write(out / 'calibration_manifest.json', {'version': 'V105', 'sha256': {name: sha(out / name) for name in CALIB_FILES}})
    print('V105 calibrated', read(out / 'calibration_risk.json'), flush=True)

def validate(out):
    out = Path(out)
    if (out / 'validation.json').exists() or (out / 'seal_manifest.json').exists():
        raise RuntimeError('Validation sealed')
    _verify_calibration(out)
    p = read(out / 'protocol.json')
    v = evaluate(p['validation_cases'], read(out / 'model.json'), read(out / 'calibration.json'), p, source_risks(out), read(out / 'calibration_risk.json'))
    v['bootstrap'] = bootstrap([r for r in v['rows'] if r['fault_count'] > 0], 105022)
    write(out / 'validation.json', v)
    write(out / 'selection.json', select(v, p['gate']))
    write(out / 'seal_manifest.json', {'version': 'V105', 'sha256': {name: sha(out / name) for name in SEALED}})
    print('V105 validation', v['topologies'], v['sensor_sleep_rounds'], read(out / 'selection.json'), flush=True)

def holdout(out):
    out = Path(out)
    if (out / 'holdout.json').exists():
        raise RuntimeError('Holdout exists')
    verify_seal(out)
    p = read(out / 'protocol.json')
    h = evaluate(p['holdout_cases'], read(out / 'model.json'), read(out / 'calibration.json'), p, source_risks(out), read(out / 'calibration_risk.json'))
    h['bootstrap'] = bootstrap([r for r in h['rows'] if r['fault_count'] > 0], 105023)
    h['deployed_policy'] = read(out / 'selection.json')['selected_policy']
    h['note'] = 'Independent sealed-policy holdout; sensor sleep means source/sensing off, not relay radio off.'
    write(out / 'holdout.json', h)
    for phase in ('validation', 'holdout'):
        write_csv(out / (phase + '_pairs.csv'), read(out / (phase + '.json'))['rows'])
    print('V105 holdout', h['topologies'], h['sensor_sleep_rounds'], flush=True)

def write_csv(path, rows):
    with Path(path).open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--phase', choices=('all', 'freeze', 'calibration', 'validation', 'holdout'), default='all')
    ap.add_argument('--out', type=Path, default=ROOT / 'outputs_v105')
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
