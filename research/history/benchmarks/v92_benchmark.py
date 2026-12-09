"""V92 preregistered synthetic generalization experiment.

Frozen V91 source. Disjoint calibration / validation / holdout by topology seed;
strata use 4x4, 5x5, 6x6 nodes in the SAME physical square plus two load regimes. Holdout locked AFTER validation.
"""
from __future__ import annotations
import argparse, csv, statistics, shutil
from dataclasses import asdict, replace
from pathlib import Path
import numpy as np
from v91_benchmark import ROOT, read, write, sha, verify_seal as verify_source_seal
from v82_benchmark import _wilson_upper
from v92_density import DensityConfig, LOAD_REGIMES
from v92_simulator import simulate
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
SOURCE = ROOT / 'outputs_v91'
RISK_NAMES = tuple((f'source_v{i}_risk.json' for i in range(84, 92)))
CHECKPOINT = ('protocol.json', 'model.json', 'calibration.json') + RISK_NAMES
CALIB_FILES = CHECKPOINT + ('calibration_pairs.csv', 'calibration_risk.json')
SEALED = CALIB_FILES + ('calibration_manifest.json', 'validation.json', 'selection.json')
ARMS = {'v69': 'v69_reactive', 'v91': 'v91_generalization_shadow', 'v92': 'v92_density_shadow'}
METRICS = ('post_attempted', 'post_delivered', 'post_mj_packet', 'post_service_rounds_60', 'post_service_rounds_75', 'post_service_rounds_90', 'post_service_auc', 'longest_post_good_service_streak', 'first_three_low_service_round', 'mean_post_connected', 'sink_neighbor_alive_mean')
SIZES = (4, 5, 6)

def plan(start, per_size):
    return [{'seed': start + 100 * j + 20 * k + i, 'side': side, 'load_regime': regime} for j, side in enumerate(SIZES) for k, regime in enumerate(LOAD_REGIMES) for i in range(per_size)]

def protocol():
    prev = read(SOURCE / 'protocol.json')
    historical = sorted(set(prev['historical_seeds'] + prev['development_seeds'] + [c['seed'] for key in ('risk_calibration_cases', 'validation_cases', 'holdout_cases') for c in prev[key]]))
    return {'version': 'V92', 'title': 'Density-Normalized Energy Modeling & Scalable ACO', 'source': 'Frozen V91 model and source V84-V91 risks; fixed-area 4x4 units; density-normalized empirical relay guard', 'historical_seeds': historical, 'development_seeds': list(range(17900, 17908)), 'risk_calibration_cases': plan(18000, 3), 'validation_cases': plan(18500, 4), 'holdout_cases': plan(19000, 6), 'rounds': 44, 'sides': list(SIZES), 'load_regimes': list(LOAD_REGIMES), 'area_side': 4.0, 'radio_range': 1.54, 'traffic_modes': list(STREAM_SCENARIOS), 'fault_modes': list(FAULT_MODES), 'v92_cfg': asdict(DensityConfig()), 'gate': {'min_route_changes': 8, 'min_changed_topologies': 4, 'min_overall_fault_service_nondegrade_fraction': 0.8, 'min_overall_fault_delivery_nondegrade_fraction': 0.8, 'min_per_stratum_service_nondegrade_fraction': 0.65, 'min_per_stratum_delivery_nondegrade_fraction': 0.65, 'min_mean_service_gain': 0.1, 'min_mean_delivery_gain': 0.0, 'max_mean_energy_ratio': 1.0, 'max_mean_energy_ratio_each_stratum': 1.006, 'min_mean_service_auc_gain': 0.0, 'min_sink_connectivity_ratio': 0.995}, 'caveat': 'The fixed-area square and two synthetic traffic-load regimes are controlled thought experiments, not validated wireless hardware.'}

def check_splits(p):
    seen = set(p['historical_seeds'])
    for k in ('development_seeds', 'risk_calibration_cases', 'validation_cases', 'holdout_cases'):
        entries = p[k]
        seeds = [x if isinstance(x, int) else x['seed'] for x in entries]
        if len(set(seeds)) != len(seeds) or set(seeds) & seen:
            raise ValueError('Overlapping topology seeds: ' + k)
        seen.update(seeds)
    for name in ('risk_calibration_cases', 'validation_cases', 'holdout_cases'):
        if set(((x['side'], x['load_regime']) for x in p[name])) != set(((s, r) for s in SIZES for r in LOAD_REGIMES)):
            raise ValueError('Missing density/load stratum')
    return True

def source_risks(out):
    return [read(Path(out) / n) for n in RISK_NAMES]

def config(p, risk):
    scale = risk['risk_scale'] if risk is not None else 1.0
    d = dict(p['v92_cfg'])
    d['max_relative_pressure_growth'] *= scale
    d['max_cv_growth'] *= scale
    d['max_critical_relay_load_growth'] *= scale
    return DensityConfig(**d)

def simulate_arm(case, arm, m, c, p, rs, r92=None):
    i = case['seed'] % 20
    traffic = STREAM_SCENARIOS[i % len(STREAM_SCENARIOS)]
    fault = FAULT_MODES[i % len(FAULT_MODES)]
    cfg = config(p, r92) if arm == 'v92_density_shadow' else None
    if arm == 'v91_generalization_shadow':
        from v91_generalization import GeneralizationConfig
        prev = read(SOURCE / 'protocol.json')
        v = dict(prev['v91_cfg'])
        v['max_relative_pressure_growth'] *= rs[7]['risk_scale']
        cfg = GeneralizationConfig(**v)
    return simulate(case['seed'], traffic, fault, arm, m, c, p['rounds'], cfg, conditional_calibration=rs[0], candidate_calibration=rs[1], service_gain_calibration=rs[2], multihorizon_calibration=rs[3], energy_service_calibration=rs[4], service_first_calibration=rs[5], lifetime_calibration=rs[6], side=case['side'], load_regime=case['load_regime'])

def evaluate(cases, m, c, p, rs, r92=None):
    rows = []
    for case in cases:
        outs = {name: simulate_arm(case, arm, m, c, p, rs, r92) for name, arm in ARMS.items()}
        assert len({tuple((x['attempted'] for x in q['trace'])) for q in outs.values()}) == 1
        assert len({tuple(((e['round'], tuple(e['failed_nodes'])) for e in q['fault_events'])) for q in outs.values()}) == 1
        row = {'seed': case['seed'], 'side': case['side'], 'nodes': case['side'] ** 2, 'load_regime': case['load_regime'], 'fault_count': outs['v69']['fault_count'], 'traffic': outs['v69']['traffic'], 'fault_mode': outs['v69']['fault_mode']}
        for name, x in outs.items():
            for metric in METRICS:
                row[f'{name}_{metric}'] = x[metric]
            row[f'{name}_accepted_rounds'] = x['accepted_rounds']
            row[f'{name}_changed_parent_nodes'] = x['changed_parent_nodes']
        rows.append(row)
    fault = [r for r in rows if r['fault_count'] > 0]

    def group_metrics(group):
        avg = lambda metric, arm: round(statistics.mean((r[f'{arm}_{metric}'] for r in group)), 7) if group else 0.0
        result = {'count': len(group), 'changes': sum((r['v92_accepted_rounds'] for r in group)), 'changed_topologies': sum((r['v92_accepted_rounds'] > 0 for r in group))}
        for metric in METRICS:
            for arm in ARMS:
                result[f'avg_{arm}_{metric}'] = avg(metric, arm)
        result['service_nondegrade'] = sum((r['v92_post_service_rounds_75'] >= r['v69_post_service_rounds_75'] for r in group))
        result['delivery_nondegrade'] = sum((r['v92_post_delivered'] >= r['v69_post_delivered'] for r in group))
        return result
    return {'topologies': len(rows), 'fault_topologies': len(fault), 'true_policy_changes': sum((r['v92_accepted_rounds'] for r in rows)), 'changed_topologies': sum((r['v92_accepted_rounds'] > 0 for r in rows)), 'fault_summary': group_metrics(fault), 'strata': {str(side): group_metrics([r for r in fault if r['side'] == side]) for side in SIZES}, 'regimes': {mode: group_metrics([r for r in fault if r['load_regime'] == mode]) for mode in LOAD_REGIMES}, 'cells': {f'{side}_{mode}': group_metrics([r for r in fault if r['side'] == side and r['load_regime'] == mode]) for side in SIZES for mode in LOAD_REGIMES}, 'rows': rows}

def fit_risk(cal):
    fault = [r for r in cal['rows'] if r['fault_count'] > 0]
    harms = sum((r['v92_post_delivered'] < r['v69_post_delivered'] or r['v92_post_service_rounds_75'] < r['v69_post_service_rounds_75'] for r in fault))
    upper = _wilson_upper(harms, len(fault))
    return {'version': 'V92', 'calibration_topologies': cal['topologies'], 'fault_topologies': len(fault), 'harm_topologies': harms, 'observed_harm_rate': round(harms / max(1, len(fault)), 7), 'wilson_upper': round(upper, 7), 'risk_scale': round(max(0.6, 1.0 - 0.25 * upper), 7), 'method': 'Wilson upper observed paired harm; heuristic scaling; no guaranteed hardware risk bound'}

def paired_bootstrap(rows, seed=91001, draws=4000):
    if not rows:
        return {}
    rng = np.random.default_rng(seed)
    ids = rng.integers(0, len(rows), (draws, len(rows)))
    out = {}
    for metric in ('post_delivered', 'post_mj_packet', 'post_service_rounds_75', 'post_service_auc'):
        for arm in ('v91', 'v92'):
            diff = np.array([r[f'{arm}_{metric}'] - r[f'v69_{metric}'] for r in rows])
            means = diff[ids].mean(axis=1)
            out[f'{arm}_minus_v69_{metric}'] = {'mean': round(float(diff.mean()), 7), 'ci95': [round(float(np.quantile(means, q)), 7) for q in (0.025, 0.975)]}
    return out

def select(val, gate):
    f = val['fault_summary']
    strata = val['cells']
    ratio = lambda a, b: a / max(1e-12, b)
    delta = lambda m: f['avg_v92_' + m] - f['avg_v69_' + m]
    checks = {'nontrivial': val['true_policy_changes'] >= gate['min_route_changes'] and val['changed_topologies'] >= gate['min_changed_topologies'], 'paired_service': f['service_nondegrade'] >= gate['min_overall_fault_service_nondegrade_fraction'] * f['count'], 'paired_delivery': f['delivery_nondegrade'] >= gate['min_overall_fault_delivery_nondegrade_fraction'] * f['count'], 'all_strata_service': all((s['service_nondegrade'] >= gate['min_per_stratum_service_nondegrade_fraction'] * s['count'] for s in strata.values())), 'all_strata_delivery': all((s['delivery_nondegrade'] >= gate['min_per_stratum_delivery_nondegrade_fraction'] * s['count'] for s in strata.values())), 'mean_service_gain': delta('post_service_rounds_75') >= gate['min_mean_service_gain'], 'mean_delivered': delta('post_delivered') >= gate['min_mean_delivery_gain'], 'mean_energy': ratio(f['avg_v92_post_mj_packet'], f['avg_v69_post_mj_packet']) <= gate['max_mean_energy_ratio'], 'all_strata_energy': all((ratio(s['avg_v92_post_mj_packet'], s['avg_v69_post_mj_packet']) <= gate['max_mean_energy_ratio_each_stratum'] for s in strata.values())), 'multi_service': delta('post_service_auc') >= gate['min_mean_service_auc_gain'], 'connectivity': ratio(f['avg_v92_mean_post_connected'], f['avg_v69_mean_post_connected']) >= gate['min_sink_connectivity_ratio']}
    approved = all(checks.values())
    return {'approved': approved, 'selected_policy': 'v92_density' if approved else 'v90_previous_in_domain_only', 'checks': checks, 'stage': 'Frozen before independent holdout', 'explanation': 'On rejection, V90 remains historically selected only on its original 5x5 domain; do not assert approval in new geometries/load regimes.'}

def _verify_checkpoint(out):
    out = Path(out)
    p = read(out / 'protocol.json')
    check_splits(p)
    verify_source_seal(SOURCE)
    if p.get('v91_seal_sha256') != sha(SOURCE / 'seal_manifest.json'):
        raise ValueError('Previous V91 seal changed')
    for n in CHECKPOINT[1:]:
        if p['frozen_sha256'][n] != sha(out / n):
            raise ValueError('Frozen checkpoint changed: ' + n)
    return True

def _verify_calibration(out):
    out = Path(out)
    _verify_checkpoint(out)
    d = read(out / 'calibration_manifest.json')
    if set(d['sha256']) != set(CALIB_FILES):
        raise ValueError('Calibration manifest incomplete')
    for n in CALIB_FILES:
        if sha(out / n) != d['sha256'][n]:
            raise ValueError('Calibration changed: ' + n)
    return True

def verify_seal(out):
    out = Path(out)
    d = read(out / 'seal_manifest.json')
    if d.get('version') != 'V92' or set(d.get('sha256', {})) != set(SEALED):
        raise ValueError('Invalid V92 seal')
    for n in SEALED:
        if sha(out / n) != d['sha256'][n]:
            raise ValueError('Seal changed: ' + n)
    return _verify_calibration(out)

def freeze(out):
    out = Path(out)
    if out.exists():
        raise RuntimeError('Destination already exists')
    verify_source_seal(SOURCE)
    p = protocol()
    check_splits(p)
    p['v91_seal_sha256'] = sha(SOURCE / 'seal_manifest.json')
    out.mkdir(parents=True)
    p['frozen_sha256'] = {}
    for n in CHECKPOINT[1:]:
        source = SOURCE / 'calibration_risk.json' if n == 'source_v91_risk.json' else SOURCE / n
        shutil.copy2(source, out / n)
        p['frozen_sha256'][n] = sha(out / n)
    write(out / 'protocol.json', p)
    print('V92 FROZEN', flush=True)

def calibrate(out):
    out = Path(out)
    if (out / 'calibration_manifest.json').exists() or (out / 'validation.json').exists():
        raise RuntimeError('Calibration already exists')
    _verify_checkpoint(out)
    p = read(out / 'protocol.json')
    r = evaluate(p['risk_calibration_cases'], read(out / 'model.json'), read(out / 'calibration.json'), p, source_risks(out))
    write_csv(out / 'calibration_pairs.csv', r['rows'])
    risk = fit_risk(r)
    write(out / 'calibration_risk.json', risk)
    write(out / 'calibration_manifest.json', {'version': 'V92', 'sha256': {n: sha(out / n) for n in CALIB_FILES}})
    print('V92 CALIBRATION', risk, flush=True)

def validate(out):
    out = Path(out)
    if (out / 'validation.json').exists() or (out / 'seal_manifest.json').exists():
        raise RuntimeError('Validation already locked')
    _verify_calibration(out)
    p = read(out / 'protocol.json')
    v = evaluate(p['validation_cases'], read(out / 'model.json'), read(out / 'calibration.json'), p, source_risks(out), read(out / 'calibration_risk.json'))
    v['bootstrap'] = paired_bootstrap([r for r in v['rows'] if r['fault_count'] > 0], 92002)
    write(out / 'validation.json', v)
    write(out / 'selection.json', select(v, p['gate']))
    write(out / 'seal_manifest.json', {'version': 'V92', 'sha256': {n: sha(out / n) for n in SEALED}})
    print('V92 VALIDATION', v['topologies'], v['true_policy_changes'], v['strata'], flush=True)
    print('V92 POLICY', read(out / 'selection.json'), flush=True)

def holdout(out):
    out = Path(out)
    if (out / 'holdout.json').exists():
        raise RuntimeError('Holdout already exists')
    verify_seal(out)
    p = read(out / 'protocol.json')
    h = evaluate(p['holdout_cases'], read(out / 'model.json'), read(out / 'calibration.json'), p, source_risks(out), read(out / 'calibration_risk.json'))
    h['bootstrap'] = paired_bootstrap([r for r in h['rows'] if r['fault_count'] > 0], 92003)
    h['stratum_bootstrap'] = {f'{s}_{regime}': paired_bootstrap([r for r in h['rows'] if r['side'] == s and r['load_regime'] == regime and (r['fault_count'] > 0)], 92004 + s * 10 + k, 3000) for s in SIZES for k, regime in enumerate(LOAD_REGIMES)}
    sel = read(out / 'selection.json')
    h['deployed_policy'] = sel['selected_policy']
    h['note'] = 'Independent holdout after sealed selection. V90 was selected only on an earlier 5x5 protocol, and is not certified for this fixed-area load-regime test.'
    write(out / 'holdout.json', h)
    for stage in ('validation', 'holdout'):
        write_csv(out / (stage + '_pairs.csv'), read(out / (stage + '.json'))['rows'])
    print('V92 HOLDOUT', h['topologies'], h['true_policy_changes'], h['strata'], flush=True)

def write_csv(path, rows):
    with Path(path).open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--phase', choices=('all', 'freeze', 'calibration', 'validation', 'holdout'), default='all')
    ap.add_argument('--out', type=Path, default=ROOT / 'outputs_v92')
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
