"""Independent paired exploratory Intel benchmark; sealed outputs unchanged."""
import csv, json, statistics
from pathlib import Path
from intel_lab import trial, ALGORITHMS

def run(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for count in (48, 54):
        for pdr in (0.12, 0.25):
            for seed in range(44053, 44057):
                a = trial(seed, count, pdr, 4, 24, False)
                b = trial(seed, count, pdr, 4, 24, True)
                for key in ALGORITHMS:
                    x, y = (a['algorithms'][key], b['algorithms'][key])
                    h = y['hill_climbing']
                    row = {'count': count, 'pdr': pdr, 'radius': 4, 'rounds': 24, 'seed': seed, 'algorithm': key, 'moves': len(h['moves'])}
                    assert x['parent_routes'] == y['parent_routes']
                    if key == 'reactive_aco':
                        assert x['summary'] == y['summary'] and x['trace'] == y['trace']
                    else:
                        assert h['after']['covered_points'] >= h['before']['covered_points']
                        assert h['after']['expected_delivered_per_round'] >= h['delivery_floor_expected'] - 1e-09
                        assert h['after']['expected_energy_mj_per_round'] <= h['before']['expected_energy_mj_per_round'] + 1e-09
                        assert set(y['sources']) <= set(map(int, y['parent_routes']))
                    for label, z in [('greedy', x), ('hc', y)]:
                        for k, v in z['summary'].items():
                            row[label + '_' + k] = v
                    if h['applied']:
                        for label, z in [('greedy', h['before']), ('hc', h['after'])]:
                            for k in ('expected_energy_mj_per_round', 'expected_delivered_per_round', 'covered_points'):
                                row[label + '_' + k] = z[k]
                    rows.append(row)
                print(count, pdr, seed, flush=True)
    cols = list(dict.fromkeys((k for r in rows for k in r)))
    with (out / 'HC_PAIRED.csv').open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    summary = []
    for count in (48, 54):
        for pdr in (0.12, 0.25):
            for key in ALGORITHMS:
                group = [r for r in rows if (r['count'], r['pdr'], r['algorithm']) == (count, pdr, key)]
                r = {'count': count, 'pdr': pdr, 'algorithm': key, 'n': len(group), 'improved_seeds': sum((x['moves'] > 0 for x in group)), 'mean_moves': statistics.mean((x['moves'] for x in group))}
                for k in cols:
                    if k.startswith(('greedy_', 'hc_')) and all((k in x for x in group)):
                        r[k] = statistics.mean((x[k] for x in group))
                summary.append(r)
    (out / 'HC_SUMMARY.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
    print('PASS', len(rows), 'paired algorithm records')
if __name__ == '__main__':
    run(Path(__file__).resolve().parents[2] / 'OUTPUT/02_BAO_CAO_VA_BIEU_DO/NCKH_REPORT')
