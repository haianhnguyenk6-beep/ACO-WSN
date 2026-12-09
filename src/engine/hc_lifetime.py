"""Counterfactual per-mote battery depletion study on measured Intel Lab PDR.

NO actual battery capacity, current draw, sensor lifetime, or field energy are measured.
Uses the frozen PDR file and documented first-order *scenario* energy constants.
Seeds, assumptions and splits are locked in LIFETIME_PROTOCOL_LOCK.json.
Python standard library only.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, random, statistics
from collections import defaultdict
from pathlib import Path
import intel_lab
import paper_research
ROOT = Path(__file__).resolve().parent
PROTOCOL = ROOT / 'LIFETIME_PROTOCOL_LOCK.json'
ARMS = paper_research.ARMS

def protocol():
    d = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    assert d['kind'] == 'exploratory_counterfactual_lifetime_v1'
    splits = [set(range(x['start'], x['start'] + x['count'])) for x in d['seed_splits'].values()]
    assert not splits[0].intersection(splits[1]), 'Overlapping seeds'
    return d

def link_scenario(links, seed, scenario):
    if scenario == 'original_pdr':
        return links
    if scenario != 'link_degradation':
        raise ValueError('Unknown scenario')
    rng = random.Random(seed * 1009 + 8804)
    return {(a, b): p * (0.5 if rng.random() < 0.2 else 1.0) for (a, b), p in sorted(links.items())}

def battery_budgets(ids, seed, capacity, scenario):
    if scenario == 'uniform_battery':
        return {i: capacity for i in ids}
    if scenario != 'heterogeneous_battery':
        raise ValueError('Unknown battery case')
    rng = random.Random(seed * 1213 + 107)
    return {i: capacity * rng.uniform(0.7, 1.3) for i in ids}

def choose_arm(ids, coords, links, mode, seed, round_i, pr, available, masks, hill_climbing=False):
    active_ids = tuple((i for i in ids if i in available))
    if not active_ids:
        return ({}, set(), set())
    reverse = intel_lab.build_reverse(links, active_ids, pr['min_pdr'])
    if mode in intel_lab.ALGORITHMS:
        parent, _ = intel_lab.optimize_routing(links, active_ids, pr['min_pdr'], mode, seed + round_i * 101, {})
    else:
        parent = intel_lab.route_tree(reverse, 'reactive_aco', random.Random(0), {}, {}, jitter=False)
    if mode in intel_lab.ALGORITHMS:
        goal = {'reactive_aco': 1.0, 'reserve_joint_aco': 0.96, 'efficiency_aco': 0.87}[mode]
        sources = set(parent) if mode == 'reactive_aco' else intel_lab.choose_sources(mode, active_ids, parent, masks, {}, seed + round_i * 31, goal)
    else:
        sources = paper_research.baseline_sources(parent, set(active_ids), masks, mode == 'greedy_dijkstra')
    sources = {n for n in sources if intel_lab.expectation_of_path(n, parent, links)}
    if hill_climbing and mode in ('reserve_joint_aco', 'efficiency_aco'):
        sources, _ = intel_lab.hill_climb_sources(sources, parent, masks, links, goal, count_sink_rx=False)
    awake = intel_lab.relay_set(sources, parent)
    return (parent, sources, awake)

def simulate(seed, count, mode, link_mode, battery_mode, capacity, pr, coords, links, hill_climbing=False):
    ids = tuple(range(1, count + 1))
    area = {i: coords[i] for i in ids}
    masks, total = intel_lab.grid_coverage(ids, area, pr['radius_m'])
    battery = battery_budgets(ids, seed, capacity, battery_mode)
    original = dict(battery)
    available = set(ids)
    fnd = None
    hnd = None
    link = link_scenario(links, seed, link_mode)
    parent = {}
    sources = set()
    awake = set()
    coverage_series = []
    delivery_series = []
    energy_series = []
    alive_series = []
    rd_first_joint_failure = None
    bad_streak = 0
    cumul_delivered = 0.0
    replans = 0
    for rd in range(1, pr['max_rounds'] + 1):
        if (rd - 1) % pr['reopt_every_rounds'] == 0:
            parent, sources, awake = choose_arm(ids, area, link, mode, seed, rd - 1, pr, available, masks, hill_climbing)
            replans += 1
        for node in sorted(sources):
            if node in available:
                battery[node] = max(0.0, battery[node] - min(battery[node], pr['sense_mj']))
        for node in sorted(awake):
            if node in available:
                battery[node] = max(0.0, battery[node] - min(battery[node], pr['awake_mj']))
        offered = sorted((n for n in sources if battery.get(n, 0) > 1e-10))
        delivered = 0
        for n in offered:
            path = intel_lab.expectation_of_path(n, parent, link)
            if not path:
                continue
            for hop, (src, dst, pdr) in enumerate(path):
                if battery.get(src, 0) + 1e-12 < pr['tx_mj']:
                    break
                if dst != 0 and battery.get(dst, 0) + 1e-12 < pr['rx_mj']:
                    break
                battery[src] -= pr['tx_mj']
                draw = random.Random(seed * 1103515245 + (rd - 1) * 12347 + n * 3911 + src * 131 + dst * 983 + hop * 1009 & 4294967295).random()
                if draw > pdr:
                    break
                if dst != 0:
                    battery[dst] -= pr['rx_mj']
                if dst == 0:
                    delivered += 1
        dead = {i for i in available if battery[i] <= 1e-10}
        if dead:
            available -= dead
            if fnd is None:
                fnd = rd
        if hnd is None and len(available) <= count // 2:
            hnd = rd
        live_sources = {n for n in sources if n in available and (path := intel_lab.expectation_of_path(n, parent, link)) and all((u in available and (v == 0 or v in available) for u, v, _ in path))}
        sensed = len(intel_lab.union_covered(masks, live_sources)) / total
        delivered_ratio = delivered / count
        consumed = sum(original.values()) - sum(battery.values())
        energy_series.append(consumed)
        coverage_series.append(sensed)
        delivery_series.append(delivered_ratio)
        alive_series.append(len(available))
        cumul_delivered += delivered
        bad = sensed < pr['joint_coverage_threshold'] or delivered_ratio < pr['joint_delivery_threshold']
        bad_streak = bad_streak + 1 if bad else 0
        if bad_streak >= pr['consecutive_failure_rounds'] and rd_first_joint_failure is None:
            rd_first_joint_failure = rd - pr['consecutive_failure_rounds'] + 1
        if not available:
            coverage_series.extend([0.0] * (pr['max_rounds'] - rd))
            delivery_series.extend([0.0] * (pr['max_rounds'] - rd))
            energy_series.extend([consumed] * (pr['max_rounds'] - rd))
            alive_series.extend([0] * (pr['max_rounds'] - rd))
            remaining = pr['max_rounds'] - rd
            if rd_first_joint_failure is None and bad_streak + remaining >= pr['consecutive_failure_rounds']:
                rd_first_joint_failure = rd - bad_streak + 1
            break
    total_energy = energy_series[-1]
    rmax = pr['max_rounds']
    r = lambda x: round(x, 6)
    joint_rounds = sum((c >= pr['joint_coverage_threshold'] and d >= pr['joint_delivery_threshold'] for c, d in zip(coverage_series, delivery_series)))
    return {'first_node_dead_round': fnd if fnd is not None else rmax + 1, 'fnd_censored': int(fnd is None), 'half_nodes_dead_round': hnd if hnd is not None else rmax + 1, 'hnd_censored': int(hnd is None), 'joint_service_end_round': rd_first_joint_failure if rd_first_joint_failure is not None else rmax + 1, 'joint_censored': int(rd_first_joint_failure is None), 'joint_service_rounds': joint_rounds, 'average_connected_coverage': r(statistics.mean(coverage_series)), 'average_delivery_per_potential': r(statistics.mean(delivery_series)), 'delivered_packets': int(cumul_delivered), 'total_sensor_energy_mj_model': r(total_energy), 'energy_per_delivered_mj_model': r(total_energy / cumul_delivered) if cumul_delivered else None, 'alive_end': alive_series[-1], 'route_recomputations': replans, 'battery_total_initial_mj': r(sum(original.values()))}
