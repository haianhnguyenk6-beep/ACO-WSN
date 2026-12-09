"""Read-only, independently implemented audit of the frozen ACO-WSN Monte Carlo CSVs.

This is an *audit of a single measured WSN topology with model-generated outcomes*,
not evidence from new field deployments or device-level energy measurements.
All outputs go to FINAL_SUBMISSION. Original protocol/results are never modified.
Standard-library CSV/statistics and optional matplotlib for plots.
"""
from __future__ import annotations
import csv, hashlib, json, math, random, statistics, argparse
from pathlib import Path
from collections import defaultdict, Counter
ROOT = Path(__file__).resolve().parent
ARMS = ('reactive_aco', 'reserve_joint_aco', 'efficiency_aco', 'dijkstra_all', 'greedy_dijkstra')
LABELS = {'reactive_aco': 'Reactive ACO', 'reserve_joint_aco': 'Causal Reserve Joint ACO', 'efficiency_aco': 'Causal Efficiency ACO', 'dijkstra_all': 'Dijkstra All-On', 'greedy_dijkstra': 'Greedy Coverage + Dijkstra'}
METRICS = ('connected_coverage', 'delivery_per_potential', 'energy_mj')
SIGN = {'connected_coverage': 1, 'delivery_per_potential': 1, 'energy_mj': -1}
LIFETIME_METRICS = ('joint_service_rounds', 'first_node_dead_round', 'total_sensor_energy_mj_model')
LIFETIME_SIGN = {'joint_service_rounds': 1, 'first_node_dead_round': 1, 'total_sensor_energy_mj_model': -1}

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read_csv(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def write_csv(path, records):
    if not records:
        return
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)

def average(vals):
    return statistics.mean(vals)

def boot_ci(values, seed, n=2000):
    rng = random.Random(seed)
    size = len(values)
    x = []
    for _ in range(n):
        x.append(sum((values[rng.randrange(size)] for i in range(size))) / size)
    x.sort()
    return (x[int(n * 0.025)], x[min(n - 1, int(n * 0.975))])

def exact_sign_p(diffs):
    x = [v for v in diffs if abs(v) > 1e-12]
    n = len(x)
    k = min(sum((v > 0 for v in x)), sum((v < 0 for v in x)))
    if not n:
        return 1.0
    return min(1.0, 2 * sum((math.comb(n, i) for i in range(k + 1))) / 2 ** n)

def holm_bonferroni(rows):
    n = len(rows)
    ordered = sorted(range(n), key=lambda i: rows[i]['p_sign_raw'])
    prev = 0.0
    for rank, i in enumerate(ordered):
        v = min(1.0, (n - rank) * rows[i]['p_sign_raw'])
        prev = max(prev, v)
        rows[i]['p_sign_holm'] = round(prev, 10)
        rows[i]['significant_05_simulation_only'] = int(prev < 0.05)

def check_groups(rows, proto, kind):
    expected = {split: set(range(spec['start'], spec['start'] + spec['count'])) for split, spec in (proto['splits'] if kind == 'primary' else proto['seed_splits']).items()}
    if kind == 'primary':
        key = lambda x: (x['split'], int(x['motes']), x['scenario'], int(x['seed']))
        scenarios = {s['id'] for s in proto['scenarios']}
        caps = {None}
        sizes = set(proto['mote_counts'])
        expected_len = sum(map(len, expected.values())) * len(sizes) * len(scenarios)
    else:
        key = lambda x: (x['split'], int(x['motes']), x['scenario'], float(x['battery_capacity_mj']), int(x['seed']))
        scenarios = {s['id'] for s in proto['experiments']}
        caps = set(proto['battery_capacity_mj_per_node'])
        sizes = set(proto['mote_counts'])
        expected_len = sum(map(len, expected.values())) * len(sizes) * len(scenarios) * len(caps)
    groups = defaultdict(list)
    for r in rows:
        assert r['split'] in expected, (kind, 'unexpected split')
        assert int(r['seed']) in expected[r['split']], (kind, 'seed outside split')
        assert int(r['motes']) in sizes and r['scenario'] in scenarios
        assert r['algorithm_key'] in ARMS
        if kind == 'primary':
            for metric in ('connected_coverage', 'sensing_coverage', 'delivery_per_potential', 'delivery_per_offered'):
                v = float(r[metric])
                assert 0 <= v <= 1 + 1e-06, (metric, v)
            assert float(r['energy_mj']) >= 0
            assert int(r['delivered_packets']) <= int(r['offered_packets']) <= int(r['potential_packets'])
        else:
            assert float(r['battery_capacity_mj']) in caps
            for cflag, ending in [('fnd_censored', 'first_node_dead_round'), ('hnd_censored', 'half_nodes_dead_round'), ('joint_censored', 'joint_service_end_round')]:
                assert int(r[cflag]) in (0, 1)
                if int(r[cflag]):
                    assert int(r[ending]) == proto['max_rounds'] + 1, (cflag, ending)
            assert int(r['joint_service_rounds']) <= proto['max_rounds']
            assert float(r['total_sensor_energy_mj_model']) <= float(r['battery_total_initial_mj']) + 0.001
        groups[key(r)].append(r['algorithm_key'])
    assert len(groups) == expected_len, (kind, len(groups), expected_len)
    assert len(rows) == expected_len * len(ARMS)
    for k, a in groups.items():
        assert len(a) == len(ARMS) and set(a) == set(ARMS), (kind, k, a)
    return {'configurations': len(groups), 'algorithm_results': len(rows), 'arms': len(ARMS), 'per_split_configs': dict(Counter((k[0] for k in groups))), 'seeds_disjoint': all((not a & b for i, a in enumerate(expected.values()) for b in list(expected.values())[i + 1:]))}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', default='FINAL_SUBMISSION')
    p.add_argument('--bootstrap', type=int, default=2000)
    args = p.parse_args()
    out = Path(args.out)
    out = out if out.is_absolute() else ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    pr = json.loads((ROOT / 'PROTOCOL_LOCK.json').read_text())
    lr = json.loads((ROOT / 'LIFETIME_PROTOCOL_LOCK.json').read_text())
    primary = read_csv(ROOT / 'NCKH_REPORT/RAW_RESULTS.csv')
    life = read_csv(ROOT / 'LIFETIME_REPORT/LIFETIME_RAW.csv')
    check_main = check_groups(primary, pr, 'primary')
    check_life = check_groups(life, lr, 'lifetime')
    provenance = json.loads((ROOT / 'data/intel_lab/PDR_PROVENANCE.json').read_text())
    assert sha(ROOT / 'data/intel_lab/connectivity.txt') == provenance['bundled_connectivity_sha256']
    assert sha(ROOT / 'PROTOCOL_LOCK.json') == json.loads((ROOT / 'NCKH_REPORT/MANIFEST.json').read_text())['protocol_sha256']
    assert sha(ROOT / 'LIFETIME_PROTOCOL_LOCK.json') == json.loads((ROOT / 'LIFETIME_REPORT/PROVENANCE.json').read_text())['protocol_sha256']
    d = defaultdict(dict)
    for x in primary:
        if x['split'] == 'holdout':
            d[x['motes'], x['scenario'], x['seed']][x['algorithm_key']] = x
    comps = []
    for ct in pr['mote_counts']:
        for scenario in [s['id'] for s in pr['scenarios']]:
            groups = sorted([(int(k[2]), v) for k, v in d.items() if int(k[0]) == ct and k[1] == scenario])
            assert len(groups) == pr['splits']['holdout']['count']
            for arm in ARMS[1:]:
                for metric in METRICS:
                    scale = 100.0 if metric != 'energy_mj' else 1.0
                    diffs = [SIGN[metric] * scale * (float(g[arm][metric]) - float(g['reactive_aco'][metric])) for _, g in groups]
                    seed = int(hashlib.sha256(f'{ct}/{scenario}/{arm}/{metric}'.encode()).hexdigest()[:8], 16)
                    l, u = boot_ci(diffs, seed, args.bootstrap)
                    comps.append({'motes': ct, 'scenario': scenario, 'arm': LABELS[arm], 'compared_to': LABELS['reactive_aco'], 'metric': metric, 'improvement_direction': 'positive means better', 'unit': 'percentage points' if metric != 'energy_mj' else 'mJ modeled', 'n_paired_seeds': len(diffs), 'mean_improvement': round(average(diffs), 6), 'bootstrap_ci95_low': round(l, 6), 'bootstrap_ci95_high': round(u, 6), 'p_sign_raw': exact_sign_p(diffs)})
    holm_bonferroni(comps)
    write_csv(out / 'PRIMARY_PAIRWISE_HOLM.csv', comps)
    means = []
    pareto = []
    sensor_only = []
    for ct in pr['mote_counts']:
        for sc in [s['id'] for s in pr['scenarios']]:
            a = {arm: {m: average([float(g[arm][m]) for (size, s, _), g in d.items() if int(size) == ct and s == sc]) for m in METRICS} for arm in ARMS}
            for arm in ARMS:
                means.append({'motes': ct, 'scenario': sc, 'algorithm': LABELS[arm], 'connected_coverage_percent': round(a[arm]['connected_coverage'] * 100, 4), 'delivery_per_potential_percent': round(a[arm]['delivery_per_potential'] * 100, 4), 'energy_mj_modeled_including_sink_rx': round(a[arm]['energy_mj'], 5), 'energy_mj_sensor_only_sensitivity': round(average((float(g[arm]['energy_mj']) - 0.045 * int(g[arm]['delivered_packets']) for (size, s, _), g in d.items() if int(size) == ct and s == sc)), 5)})
                dominated_by = []
                for b in ARMS:
                    if b == arm:
                        continue
                    better_or_equal = a[b]['connected_coverage'] >= a[arm]['connected_coverage'] - 1e-12 and a[b]['delivery_per_potential'] >= a[arm]['delivery_per_potential'] - 1e-12 and (a[b]['energy_mj'] <= a[arm]['energy_mj'] + 1e-12)
                    strictly_better = a[b]['connected_coverage'] > a[arm]['connected_coverage'] + 1e-12 or a[b]['delivery_per_potential'] > a[arm]['delivery_per_potential'] + 1e-12 or a[b]['energy_mj'] < a[arm]['energy_mj'] - 1e-12
                    if better_or_equal and strictly_better:
                        dominated_by.append(LABELS[b])
                pareto.append({'motes': ct, 'scenario': sc, 'algorithm': LABELS[arm], 'pareto_nondominated_means': int(not dominated_by), 'dominated_by': '; '.join(dominated_by)})
    write_csv(out / 'HOLDOUT_MEANS.csv', means)
    for ct in pr['mote_counts']:
        for sc in [x['id'] for x in pr['scenarios']]:
            grp = [g for (size, s, seed), g in d.items() if int(size) == ct and s == sc]
            for arm in ARMS:
                full = average((float(g[arm]['energy_mj']) for g in grp))
                sink = average((0.045 * int(g[arm]['delivered_packets']) for g in grp))
                sensor_only.append({'motes': ct, 'scenario': sc, 'algorithm': LABELS[arm], 'original_energy_mj_model_including_sink_rx': round(full, 6), 'removed_sink_rx_energy_mj_model': round(sink, 6), 'sensor_only_energy_mj_sensitivity': round(full - sink, 6), 'sink_rx_fraction_percent': round(100 * sink / full, 4), 'note': 'computed sensitivity; locked original benchmark left untouched'})
    write_csv(out / 'ENERGY_SCOPE_SENSITIVITY.csv', sensor_only)
    write_csv(out / 'PARETO_HOLDOUT.csv', pareto)
    dl = defaultdict(dict)
    for x in life:
        if x['split'] == 'holdout':
            dl[x['motes'], x['scenario'], float(x['battery_capacity_mj']), x['seed']][x['algorithm_key']] = x
    lifetime = []
    for ct in lr['mote_counts']:
        for sc in [x['id'] for x in lr['experiments']]:
            for cap in lr['battery_capacity_mj_per_node']:
                groups = sorted([(int(k[3]), v) for k, v in dl.items() if int(k[0]) == ct and k[1] == sc and (k[2] == cap)])
                assert len(groups) == lr['seed_splits']['holdout']['count']
                for arm in ARMS:
                    for metric in LIFETIME_METRICS:
                        vals = [float(g[arm][metric]) for _, g in groups]
                        seed = int(hashlib.sha256(f'life/{ct}/{sc}/{cap}/{arm}/{metric}'.encode()).hexdigest()[:8], 16)
                        l, u = boot_ci(vals, seed, args.bootstrap)
                        diff = [LIFETIME_SIGN[metric] * (float(g[arm][metric]) - float(g['reactive_aco'][metric])) for _, g in groups] if arm != 'reactive_aco' else [0.0] * len(vals)
                        ld, ud = boot_ci(diff, seed + 43, args.bootstrap)
                        lifetime.append({'motes': ct, 'scenario': sc, 'battery_mj_per_node_model': cap, 'algorithm': LABELS[arm], 'metric': metric, 'n_paired_seeds': len(vals), 'mean': round(average(vals), 5), 'mean_ci95_low': round(l, 5), 'mean_ci95_high': round(u, 5), 'advantage_vs_reactive': round(average(diff), 5), 'advantage_ci95_low': round(ld, 5), 'advantage_ci95_high': round(ud, 5), 'advantage_positive_is_better': 1, 'censored_count': sum((int(g[arm].get('fnd_censored', 0)) for _, g in groups)) if metric == 'first_node_dead_round' else None})
    write_csv(out / 'LIFETIME_BOOTSTRAP_CI.csv', lifetime)
    audit = {'type': 'reviewer_audit_without_new_measurements', 'study_input': 'single Intel Berkeley Lab deployment; positions and time-averaged directed PDR are measured', 'all_coverage_delivery_energy_lifetime_outcomes': 'modeled / Monte Carlo simulation, NOT device measurements', 'primary': check_main, 'lifetime': check_life, 'source_provenance': {'connectivity_sha256': sha(ROOT / 'data/intel_lab/connectivity.txt'), 'source_git_blob_sha1': provenance['source_git_blob_sha1'], 'PDR_links': 2916}, 'frozen_protocols': {'primary_sha256': sha(ROOT / 'PROTOCOL_LOCK.json'), 'lifetime_sha256': sha(ROOT / 'LIFETIME_PROTOCOL_LOCK.json')}, 'source_result_sha256': {'primary_csv': sha(ROOT / 'NCKH_REPORT/RAW_RESULTS.csv'), 'lifetime_csv': sha(ROOT / 'LIFETIME_REPORT/LIFETIME_RAW.csv')}, 'posthoc_statistics': {'unit': 'paired Monte Carlo seed on same measured topology', 'bootstrap_iterations': args.bootstrap, 'sign_test': 'two-sided exact conditional sign test on nonzero paired differences', 'holm_family': f'{len(comps)} primary comparisons across 2 sizes x 3 scenarios x 4 other arms x 3 metrics', 'not_new_field_evidence': True, 'energy_scope_warning': 'Primary model includes 0.045mJ Sink Rx per delivered packet; lifetime model excludes Sink. See ENERGY_SCOPE_SENSITIVITY.csv.'}, 'outputs': {'primary_comparisons': len(comps), 'lifetime_table_rows': len(lifetime), 'pareto_rows': len(pareto)}, 'publication_readiness': 'Ready for supervised simulation-study presentation; NOT sufficient to claim hardware-validated battery lifetime or journal acceptance.'}
    (out / 'AUDIT_VERIFICATION.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps({'primary': check_main, 'lifetime': check_life, 'comparisons': len(comps), 'lifetime_rows': len(lifetime), 'holm_significant': sum((x['significant_05_simulation_only'] for x in comps))}, indent=2))
    return (means, comps, lifetime, pareto)
if __name__ == '__main__':
    main()
