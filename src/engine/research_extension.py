"""Read-only research presentation endpoints.

No frozen benchmark files or source algorithms are modified. ACO snapshots are a
faithful replay of intel_lab.optimize_routing's RNG, graph search and pheromone
updates. They are meant to EXPLAIN a static pre-round routing optimization,
not to claim online adaptation in Intel Lab.
"""
from __future__ import annotations
import csv
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import math
import random
import intel_lab
ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / 'NCKH_REPORT' / 'RAW_RESULTS.csv'
PROTOCOL_PATH = ROOT / 'PROTOCOL_LOCK.json'
ALGORITHMS = {'reactive_aco': 'Reactive ACO', 'reserve_joint_aco': 'Causal Reserve Joint ACO', 'efficiency_aco': 'Causal Efficiency ACO', 'dijkstra_all': 'Dijkstra All-On (không ACO)', 'greedy_dijkstra': 'Greedy Coverage + Dijkstra (không ACO)'}
METRICS = ('connected_coverage', 'sensing_coverage', 'delivery_per_potential', 'delivery_per_offered', 'energy_mj', 'energy_per_delivery_mj', 'active_sensors', 'relay_awake')

@lru_cache(maxsize=1)
def protocol():
    return json.loads(PROTOCOL_PATH.read_text(encoding='utf-8'))

@lru_cache(maxsize=1)
def raw_rows():
    with CSV_PATH.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 2880:
        raise ValueError(f'Expected original 2880 study rows, found {len(rows)}')
    allowed = set(ALGORITHMS)
    for row in rows:
        if row['algorithm_key'] not in allowed:
            raise ValueError('Unknown algorithm in frozen NCKH results')
    return rows

def _average(values):
    return round(sum(values) / len(values), 7) if values else None

def study_design():
    p = protocol()
    return {'source': 'PROTOCOL_LOCK.json + NCKH_REPORT/RAW_RESULTS.csv', 'protocol_id': p['study_protocol'], 'splits': {k: {'count': v['count'], 'start': v['start'], 'end': v['start'] + v['count'] - 1} for k, v in p['splits'].items()}, 'scenarios': p['scenarios'], 'mote_counts': p['mote_counts'], 'rounds': p['scenarios'][0]['rounds'], 'algorithm_names': ALGORITHMS, 'total_rows': len(raw_rows()), 'notes': ['Seed là lần lặp Monte Carlo trên CÙNG một mạng Intel Lab và cùng ma trận PDR trung bình, không phải các deployment độc lập.', 'Coverage đo bằng đĩa cảm nhận giả định trên hình chữ nhật, không phải đo phủ thực địa.', 'Gói nhận và năng lượng là kết quả mô phỏng; không có số đo mJ thực từ cảm biến.', 'Kết quả NCKH Intel Lab độc lập với validation 15/15 đã khóa của mô phỏng trước.']}

def five_comparison(split='holdout', scenario='base', motes=48):
    p = protocol()
    if split not in p['splits'] or scenario not in [s['id'] for s in p['scenarios']] or motes not in p['mote_counts']:
        raise ValueError('Invalid experiment filter')
    selected = [r for r in raw_rows() if r['split'] == split and r['scenario'] == scenario and (int(r['motes']) == motes)]
    groups = defaultdict(list)
    for r in selected:
        groups[r['algorithm_key']].append(r)
    seedlist = sorted({int(r['seed']) for r in selected})
    if len(seedlist) != p['splits'][split]['count'] or any((len(groups[k]) != len(seedlist) for k in ALGORITHMS)):
        raise ValueError('Frozen study split is incomplete')
    data = []
    for key, name in ALGORITHMS.items():
        recs = sorted(groups[key], key=lambda r: int(r['seed']))
        means = {m: _average([float(r[m]) for r in recs]) for m in METRICS}
        data.append({'key': key, 'name': name, 'seeds': len(recs), 'means': means, 'series': [{'seed': int(r['seed']), **{m: float(r[m]) for m in METRICS}} for r in recs]})
    return {'source': 'NCKH_REPORT/RAW_RESULTS.csv (frozen; no rerun)', 'split': split, 'scenario': scenario, 'motes': motes, 'seed_count': len(seedlist), 'rounds': next((x['rounds'] for x in p['scenarios'] if x['id'] == scenario)), 'algorithms': data, 'seeds': seedlist, 'note': 'Các giá trị trong biểu đồ là kết quả mô phỏng trên PDR đo thực; cùng seed/đầu vào cho cả 5 thuật toán.'}
ACO_KEYS = ('reactive_aco', 'reserve_joint_aco', 'efficiency_aco')

def three_comparison(split='holdout', scenario='base', motes=48):
    p = protocol()
    if split not in p['splits'] or scenario not in [x['id'] for x in p['scenarios']] or motes not in p['mote_counts']:
        raise ValueError('Invalid experiment filter')
    with (ROOT / 'NCKH_REPORT' / 'RAW_3_ACO.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 1728 or {r['algorithm_key'] for r in rows} != set(ACO_KEYS):
        raise ValueError('Invalid three-ACO dataset')
    selected = [r for r in rows if r['split'] == split and r['scenario'] == scenario and (int(r['motes']) == motes)]
    seeds = sorted({int(r['seed']) for r in selected})
    if len(seeds) != p['splits'][split]['count']:
        raise ValueError('Incomplete seed set')
    data = []
    for key in ACO_KEYS:
        recs = sorted([r for r in selected if r['algorithm_key'] == key], key=lambda r: int(r['seed']))
        if [int(r['seed']) for r in recs] != seeds:
            raise ValueError('Unpaired seed set')
        data.append({'key': key, 'name': ALGORITHMS[key], 'seeds': len(recs), 'means': {m: _average([float(r[m]) for r in recs]) for m in METRICS}, 'series': [{'seed': int(r['seed']), **{m: float(r[m]) for m in METRICS}} for r in recs]})
    return {'source': 'NCKH_REPORT/RAW_3_ACO.csv (kết quả đã khóa)', 'split': split, 'scenario': scenario, 'motes': motes, 'seed_count': len(seeds), 'rounds': next((x['rounds'] for x in p['scenarios'] if x['id'] == scenario)), 'algorithms': data, 'seeds': seeds, 'note': 'Ba ACO trên cùng seed; kết quả mô hình sử dụng PDR đo thực.'}

def live_three(seed=44053, count=48, min_pdr=0.12, radius=4.0, rounds=24, hill_climbing=False, greedy=None):
    """Run ONLY 3 ACO variants on Intel Lab input; no non-ACO baselines."""
    if not 0 <= seed <= 999999 or count not in (48, 54) or (not 0.01 <= min_pdr <= 0.8) or (not 2 <= radius <= 9) or (rounds != 24):
        raise ValueError('Invalid ACO trial parameters (rounds must be 24)')
    trial = intel_lab.trial(seed, count, min_pdr, radius, rounds, hill_climbing=hill_climbing, greedy=greedy)
    rows = []
    for key in ACO_KEYS:
        summary = trial['algorithms'][key]['summary']
        rows.append({'key': key, 'name': ALGORITHMS[key], 'connected_coverage': summary['mean_connected_coverage'], 'sensing_coverage': summary['mean_sensing_coverage'], 'delivery_per_potential': summary['mean_delivery_over_potential'], 'energy_mj': summary['total_energy_mj_model'], 'active_sensors': summary['sensing_nodes'], 'delivered_packets': summary['delivered_packets']})
    return {'seed': seed, 'motes': count, 'pdr': min_pdr, 'radius_m': radius, 'rounds': rounds, 'algorithms': rows, 'experiment_mode': trial['experiment_mode'], 'greedy': greedy, 'hill_climbing': bool(hill_climbing), 'source': 'NEW exploratory 3-ACO run on measured Intel Lab positions/PDR', 'warning': 'Modeled results with bundled measured voltage; not directly comparable to the older frozen pre-voltage CSV. No sealed data modified.'}

def _edge_summary(pheromone, parent):
    top = sorted(pheromone.items(), key=lambda x: (-x[1], x[0]))[:12]
    return [{'from': u, 'to': v, 'tau': round(t, 5), 'selected': parent.get(u) == v} for (u, v), t in top]

def _safe_parent(parent, n):
    for i in parent:
        node = i
        seen = set()
        while node != 0:
            if node in seen or node not in parent or len(seen) > n:
                return False
            seen.add(node)
            node = parent[node]
    return True

def aco_steps(seed=44053, count=48, min_pdr=0.12, mode='reactive_aco', radius=4.0):
    if mode not in intel_lab.ALGORITHMS or not 0 <= seed <= 999999 or count not in (48, 54) or (not 0.01 <= min_pdr <= 0.8) or (not 2 <= radius <= 9):
        raise ValueError('Invalid ACO explanation parameters')
    coords = intel_lab.locations()
    links = intel_lab.parse_connectivity()
    ids = tuple(range(1, count + 1))
    incoming = intel_lab.build_reverse(links, ids, min_pdr)
    rng = random.Random(seed * 43 + {'reactive_aco': 11, 'reserve_joint_aco': 13, 'efficiency_aco': 17}[mode])
    pheromone = {(s, r): 1.0 for r, items in incoming.items() for s, _ in items}
    voltage = {}
    log = intel_lab.DATA / 'data.txt.gz'
    if log.exists():
        byday = intel_lab.day_voltage(str(log), log.stat().st_mtime_ns)
        if byday:
            voltage = byday[sorted(byday)[0]]
    best = {}
    best_score = float('inf')
    snap = []
    ants = 9
    iterations = 6
    for it in range(iterations):
        winners = []
        for _ in range(ants):
            candidate = intel_lab.route_tree(incoming, mode, rng, pheromone, voltage)
            value = intel_lab.route_metric(candidate, links, ids, mode, voltage)
            if value < best_score:
                best_score = value
                best = dict(candidate)
            winners.append((value, candidate))
        for edge in pheromone:
            pheromone[edge] = max(0.15, pheromone[edge] * 0.83)
        winner_score, winner = min(winners, key=lambda x: x[0])
        for mote, receiver in winner.items():
            pheromone[mote, receiver] += 1.3
        if not _safe_parent(best, len(ids)):
            raise AssertionError('ACO replay produced invalid parent tree')
        snap.append({'iteration': it + 1, 'ants_examined': (it + 1) * ants, 'iteration_best_score': round(winner_score, 5), 'best_score': round(best_score, 5), 'connected': len(best), 'parent_routes': {str(k): v for k, v in sorted(best.items())}, 'pheromone_top': _edge_summary(pheromone, best), 'tau_min': round(min(pheromone.values()), 5) if pheromone else None, 'tau_max': round(max(pheromone.values()), 5) if pheromone else None})
    production, evals = intel_lab.optimize_routing(links, ids, min_pdr, mode, seed, voltage)
    if best != production or evals != ants * iterations:
        raise AssertionError('ACO explanation does not match production algorithm')
    masks, grid_n = intel_lab.grid_coverage(ids, coords, radius)
    active = intel_lab.choose_sources(mode, ids, best, masks, voltage, seed, goal=0.96 if mode == 'reserve_joint_aco' else 0.87)
    sensing = len(intel_lab.union_covered(masks, active)) / grid_n
    connected = {n for n in active if intel_lab.expectation_of_path(n, best, links)}
    cc = len(intel_lab.union_covered(masks, connected)) / grid_n
    return {'mode': mode, 'label': intel_lab.NAMES[mode], 'seed': seed, 'count': count, 'min_pdr': min_pdr, 'radius_m': radius, 'measured_positions': True, 'pdr': 'aggregate observed, 16-bit quantized offline', 'sink_display': 'schematic_only', 'nodes': [{'id': i, 'x': coords[i][0], 'y': coords[i][1]} for i in ids], 'sink': {'id': 0, 'x': sum((coords[i][0] for i in ids)) / len(ids), 'y': sum((coords[i][1] for i in ids)) / len(ids)}, 'steps': snap, 'final_sources': sorted(active), 'final_connected_coverage': round(cc, 6), 'final_sensing_coverage': round(sensing, 6), 'iterations': iterations, 'ants_per_iteration': ants, 'evaluations': evals, 'algorithm_note': 'Thực hiện một lần trước mô phỏng 24 vòng, KHÔNG phải ACO tự điều chỉnh tuyến mỗi vòng.', 'formula': 'base=(0.1-ln(max(0.0001,PDR))); cost=base*penalty_voltage*jitter/(tau^0.36); tau=max(0.15,0.83*tau), winner edges += 1.3', 'voltage_source': 'measured first recorded day in bundled Intel Lab log' if voltage else 'default 2.7 V; voltage log not available'}

def live_five(seed=44053, count=48, min_pdr=0.12, radius=4.0, rounds=24):
    """Run 3 Intel ACO variants and two no-ACO baselines on identical inputs.

    Exploratory only: does not alter frozen CSV, validation, or policy selection.
    All arms share the same seed and sender/hop Bernoulli draws as paper_research.
    """
    if not 0 <= seed <= 999999 or count not in (48, 54) or (not 0.01 <= min_pdr <= 0.8) or (not 2 <= radius <= 9) or (rounds != 24):
        raise ValueError('Invalid live experiment parameters (rounds must be 24)')
    from paper_research import eval_baseline
    trial = intel_lab.trial(seed, count, min_pdr, radius, rounds)
    coords = intel_lab.locations()
    links = intel_lab.parse_connectivity()
    result = {key: trial['algorithms'][key]['summary'] for key in intel_lab.ALGORITHMS}
    result['dijkstra_all'] = eval_baseline(seed, count, min_pdr, radius, rounds, False, coords, links)
    result['greedy_dijkstra'] = eval_baseline(seed, count, min_pdr, radius, rounds, True, coords, links)
    rows = []
    for key, name in ALGORITHMS.items():
        r = result[key]
        rows.append({'key': key, 'name': name, 'connected_coverage': r['mean_connected_coverage'], 'sensing_coverage': r['mean_sensing_coverage'], 'delivery_per_potential': r['mean_delivery_over_potential'], 'energy_mj': r['total_energy_mj_model'], 'active_sensors': r['sensing_nodes'], 'delivered_packets': r['delivered_packets']})
    return {'seed': seed, 'motes': count, 'pdr': min_pdr, 'radius_m': radius, 'rounds': rounds, 'algorithms': rows, 'source': 'NEW exploratory paired run on measured Intel Lab positions/PDR', 'warning': 'New simulated data. Bundled measured voltage can change ACO decisions vs historical pre-voltage CSV. Frozen study and historical validation are unchanged.'}
