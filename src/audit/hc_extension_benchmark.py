"""Independent exploratory paired study; does not replace frozen validation."""
import csv, json, statistics
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
OUT = Path(__file__).resolve().parents[2] / 'OUTPUT/02_BAO_CAO_VA_BIEU_DO/NCKH_REPORT'

def synthetic(job):
    from app import simulate_once
    seed, fault = job
    q = {'side': ['7'], 'seed': [str(seed)], 'traffic': ['surge'], 'fault': [fault], 'regime': ['aggregate_matched']}
    a = simulate_once({**q, 'hc': ['0']})['runs']
    b = simulate_once({**q, 'hc': ['1']})['runs']
    rows = []
    for k in ('v69', 'v105', 'v113'):
        x, y = (a[k], b[k])
        assert [z['attempted'] for z in x['trace']] == [z['attempted'] for z in y['trace']]
        assert [(z['round'], z['failed_nodes']) for z in x['fault_events']] == [(z['round'], z['failed_nodes']) for z in y['fault_events']]
        if k == 'v69':
            assert x['trace'] == y['trace']
        row = {'seed': seed, 'fault': fault, 'algorithm': {'v69': 'reactive_aco', 'v105': 'reserve_joint_aco', 'v113': 'efficiency_aco'}[k], 'hc_moves': y['hc_moves']}
        for m in ('energy_mj', 'delivered', 'generated', 'mean_post_connected_coverage', 'post_joint_service_coverage_75', 'awake_sensor_rounds'):
            row['off_' + m] = x[m]
            row['on_' + m] = y[m]
        rows.append(row)
    return rows

def lifetime(job):
    import hc_lifetime as l
    import intel_lab as il
    seed, count, scenario = job
    pr = l.protocol()
    cap = 12.0
    coords = il.locations()
    links = il.parse_connectivity()
    exp = next((e for e in pr['experiments'] if e['id'] == scenario))
    rows = []
    for mode in il.ALGORITHMS:
        a = l.simulate(seed, count, mode, exp['link_mode'], exp['battery_mode'], cap, pr, coords, links, False)
        b = l.simulate(seed, count, mode, exp['link_mode'], exp['battery_mode'], cap, pr, coords, links, True)
        if mode == 'reactive_aco':
            assert a == b
        rows.append({'seed': seed, 'count': count, 'scenario': scenario, 'battery_mj': cap, 'algorithm': mode, **{'off_' + k: v for k, v in a.items()}, **{'on_' + k: v for k, v in b.items()}})
    return rows

def write(name, rows):
    with (OUT / name).open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def main():
    with ProcessPoolExecutor(max_workers=4) as pool:
        s = []
        l = []
        for r in pool.map(synthetic, [(s, f) for s in (61000, 61001) for f in ('none', 'single_relay')]):
            s.extend(r)
            print('synthetic', len(s), flush=True)
        write('HC_SYNTHETIC_PAIRED.csv', s)
        for r in pool.map(lifetime, [(s, c, 'nominal') for s in range(91000, 91004) for c in (48, 54)]):
            l.extend(r)
            print('lifetime', len(l), flush=True)
        write('HC_LIFETIME_PAIRED.csv', l)
    summary = {}
    for key, rows, fields in [('synthetic', s, ('energy_mj', 'delivered', 'mean_post_connected_coverage', 'post_joint_service_coverage_75')), ('lifetime', l, ('first_node_dead_round', 'fnd_censored', 'half_nodes_dead_round', 'hnd_censored', 'joint_service_end_round', 'joint_censored', 'joint_service_rounds', 'average_connected_coverage', 'delivered_packets', 'total_sensor_energy_mj_model'))]:
        groups = {}
        for row in rows:
            g = (row['algorithm'], row.get('count', 7), row.get('scenario', row.get('fault')))
            groups.setdefault(g, []).append(row)
        summary[key] = [{'algorithm': g[0], 'size': g[1], 'scenario': g[2], 'n': len(rr), **({'moves_total': sum((r['hc_moves'] for r in rr))} if key == 'synthetic' else {}), **{f'{mode}_{metric}': statistics.mean((r[f'{mode}_{metric}'] for r in rr)) for mode in ('off', 'on') for metric in fields}} for g, rr in groups.items()]
    (OUT / 'HC_EXTENSION_SUMMARY.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
if __name__ == '__main__':
    main()
