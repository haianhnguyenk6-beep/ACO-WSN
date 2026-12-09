"""V75: Critical relay protection and retrospective load-aware route rotation.

A routing decision receives only the observed/current topology, battery levels,
completed traffic history and frozen V69 predictor. No future packet/fault oracle.
'Lifetime' is a demand-based proxy; validation/holdout measure realized service.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict
import heapq
import math
import random
from v68_core import edge_tx, RX
from v69_data import observed_rates, energy_from_rates
from v73_faults import physical_reachable, check_rooted_repair
from v74_balancer import load_balance_metrics, sink_neighbors

@dataclass(frozen=True)
class CriticalConfig:
    retry_interval: int = 3
    cooldown_rounds: int = 2
    ants: int = 5
    iterations: int = 3
    penalty_strengths: tuple = (0.1, 0.3, 0.55, 0.85, 1.2)
    evaporation: float = 0.17
    max_energy_increase: float = 0.022
    max_forecast_increase: float = 0.035
    max_min_upper_reserve_loss: float = 0.035
    max_worst_pressure_increase: float = 0.018
    min_sink_lifetime_gain: float = 0.016
    min_network_lifetime_gain: float = 0.009
    min_energy_gain: float = 0.005

def critical_relay_scores(net, battery):
    """Physical single-node removal impact, with only *present* powered edges."""
    present = physical_reachable(net, battery) - {0}
    result = {}
    for i in present:
        modified = battery.copy()
        modified[i] = 0.0
        still = physical_reachable(net, modified) - {0}
        affected = max(0, len(present) - 1 - len(still))
        result[i] = 1.0 + 2.0 * affected / max(1, len(present) - 1) + (1.0 if i in sink_neighbors(net) else 0.0)
    return result

def _weighted_candidate(net, battery, past_loads, critical, usage, pheromone, rng, strength, jitter):
    """Dijkstra outward from sink with strictly positive edge costs; no cycles."""
    dist = {0: 0.0}
    parent = {}
    queue = [(0.0, 0)]
    while queue:
        best, u = heapq.heappop(queue)
        if best > dist[u] + 1e-12:
            continue
        for v, d in net.edges[u].items():
            if battery[v] <= 1e-12:
                continue
            pressure = 0.0 if u == 0 else past_loads[u] / max(0.12, battery[u])
            relay_penalty = 0.0 if u == 0 else strength * critical.get(u, 1.0) * pressure * (1.0 + 0.25 * usage.get(u, 0.0))
            tau = max(0.2, pheromone.get((v, u), 1.0))
            noise = max(0.6, 1.0 + jitter * (2 * rng.random() - 1))
            edge_cost = (edge_tx(d) + RX + relay_penalty) * noise / tau ** 0.35
            proposal = best + edge_cost
            if proposal < dist.get(v, math.inf) - 1e-12:
                dist[v] = proposal
                parent[v] = u
                heapq.heappush(queue, (proposal, v))
    return parent

class CriticalRelayScheduler:

    def __init__(self, seed: int, config: CriticalConfig | None=None):
        self.seed = int(seed)
        self.config = config or CriticalConfig()
        self.pheromone = defaultdict(lambda: 1.0)
        self.past_usage = defaultdict(float)
        self.last_accepted_round = -10 ** 9
        self.searches = 0

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset()):
        cfg = self.config
        info = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'no_safe_candidate'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**info, 'reason': 'invalid_baseline'})
        if round_idx - self.last_accepted_round <= cfg.cooldown_rounds:
            return (baseline, {**info, 'reason': 'cooldown'})
        before = load_balance_metrics(net, baseline, battery, history, model, calibration)
        if not before['valid']:
            return (baseline, {**info, 'reason': 'invalid_current_metrics'})
        self.searches += 1
        critical = critical_relay_scores(net, battery)
        rng = random.Random(self.seed * 1000003 + int(round_idx) * 7927 + 75000013)
        seen = {tuple(sorted(baseline.items()))}
        candidates = []
        prior_rates = observed_rates(history, len(battery))
        loads = energy_from_rates(net, baseline, prior_rates)
        for t in range(cfg.iterations):
            for ant in range(cfg.ants):
                strength = cfg.penalty_strengths[(t * cfg.ants + ant) % len(cfg.penalty_strengths)]
                tree = _weighted_candidate(net, battery, loads, critical, self.past_usage, self.pheromone, rng, strength, 0.08 + 0.05 * (ant % 3))
                key = tuple(sorted(tree.items()))
                if key in seen:
                    continue
                seen.add(key)
                metrics = load_balance_metrics(net, tree, battery, history, model, calibration)
                if metrics['valid'] and metrics['reachable'] == before['reachable']:
                    candidates.append((tree, metrics))
            for edge in list(self.pheromone):
                self.pheromone[edge] = max(0.2, self.pheromone[edge] * (1.0 - cfg.evaporation))
            leaders = sorted(candidates, key=lambda e: (-e[1]['sink_lifetime_proxy'], -e[1]['network_lifetime_proxy'], e[1]['total_mj_round']))[:3]
            for tree, m in leaders:
                bonus = 0.08 * min(3.0, m['sink_lifetime_proxy'] / max(1e-06, before['sink_lifetime_proxy']))
                for edge in tree.items():
                    self.pheromone[edge] += bonus
            if leaders:
                loads = leaders[0][1]['loads']
        safe = []
        for tree, m in candidates:
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if not changed:
                continue
            guard = m['total_mj_round'] <= before['total_mj_round'] * (1.0 + cfg.max_energy_increase) and m['forecast_mj_5round'] <= before['forecast_mj_5round'] * (1.0 + cfg.max_forecast_increase) and (m['min_upper_reserve'] >= before['min_upper_reserve'] - cfg.max_min_upper_reserve_loss) and (m['worst_pressure'] <= before['worst_pressure'] + cfg.max_worst_pressure_increase)
            lifetime_gain = m['sink_lifetime_proxy'] / max(1e-08, before['sink_lifetime_proxy']) - 1.0
            bottleneck_gain = m['network_lifetime_proxy'] / max(1e-08, before['network_lifetime_proxy']) - 1.0
            energy_gain = 1.0 - m['total_mj_round'] / max(1e-08, before['total_mj_round'])
            useful = lifetime_gain >= cfg.min_sink_lifetime_gain and bottleneck_gain >= -0.02 or (bottleneck_gain >= cfg.min_network_lifetime_gain and lifetime_gain >= -0.005) or (energy_gain >= cfg.min_energy_gain and lifetime_gain >= -0.005)
            if guard and useful:
                score = 0.58 * lifetime_gain + 0.24 * bottleneck_gain + 0.18 * energy_gain
                safe.append((score, -changed, tree, m, changed))
        if not safe:
            return (baseline, {**info, 'alternatives': len(candidates)})
        score, _, tree, m, changed = max(safe, key=lambda item: (item[0], item[1]))
        chosen_loads = energy_from_rates(net, tree, prior_rates)
        for relay in sink_neighbors(net):
            self.past_usage[relay] = 0.75 * self.past_usage[relay] + 0.25 * (chosen_loads[relay] / max(0.15, battery[relay]))
        self.last_accepted_round = round_idx
        return (tree, {'accepted': True, 'changed_nodes': changed, 'alternatives': len(candidates), 'pareto_candidates': len(safe), 'reason': 'critical_relay_rotation', 'sink_lifetime_proxy_gain': round(m['sink_lifetime_proxy'] - before['sink_lifetime_proxy'], 6), 'predicted_energy_delta_round': round(m['total_mj_round'] - before['total_mj_round'], 6), 'critical_relays_evaluated': len(critical)})
