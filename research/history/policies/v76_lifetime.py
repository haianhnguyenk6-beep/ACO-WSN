"""V76: causal projected service lifetime and adaptive relay scheduling.

This is a *proxy*, never an oracle: all projected demand comes from *completed*
rounds. The fault schedule and future synthetic packet trace are not used here.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict
import math, random
from v69_data import observed_rates, energy_from_rates, source_paths
from v73_faults import check_rooted_repair
from v74_balancer import load_balance_metrics, sink_neighbors
from v75_scheduler import critical_relay_scores, _weighted_candidate

@dataclass(frozen=True)
class LifetimeConfig:
    retry_interval: int = 3
    cooldown_rounds: int = 2
    ants: int = 6
    iterations: int = 3
    horizon_rounds: int = 16
    pheromone_evaporation: float = 0.18
    penalty_strengths: tuple = (0.08, 0.2, 0.4, 0.65, 1.0, 1.5)
    min_proxy_service_gain: float = 0.01
    min_energy_gain: float = 0.006
    min_sink_proxy_gain: float = 0.012
    max_round_energy_increase: float = 0.025
    max_forecast_increase: float = 0.04
    max_reserve_loss: float = 0.04
    max_pressure_increase: float = 0.025
    min_projected_service_ratio: float = 0.998

def projected_service(net, tree, battery, history, horizon=16):
    """Expected service under stationary historical Bernoulli emission rates.

    This deliberately does NOT use a future trace, failure labels, or learned
    hindsight. Fixed-route counterfactual is an estimated scenario, NOT a
    guarantee that the actual network lasts this many rounds.
    """
    if not 1 <= horizon <= 60:
        raise ValueError('Invalid projected horizon')
    if not check_rooted_repair(net, tree, battery):
        return {'expected_service_rounds': 0.0, 'first_three_low_proxy': 1, 'expected_delivered': 0.0, 'sink_relay_survival_sum': 0.0, 'expected_quality': 0.0}
    rates = observed_rates(history, len(battery))
    paths = source_paths(net, tree)
    sink_nodes = [i for i in sink_neighbors(net) if i in tree and tree[i] == 0]
    current = [max(0.0, float(x)) for x in battery]
    expected_packets = sum(rates[1:])
    delivered_total = 0.0
    services = 0.0
    relay_sum = 0.0
    low_streak = 0
    first_three = horizon + 1
    for t in range(horizon):
        loads = energy_from_rates(net, tree, rates)
        available = {i for i in range(1, len(current)) if current[i] > 1e-12}
        served = 0.0
        for src, path in paths.items():
            if src not in available:
                continue
            if all((u in available and (v == 0 or v in available) for u, v in path)):
                served += rates[src]
        ratio = served / max(1e-09, expected_packets)
        services += min(1.0, ratio / 0.75) if ratio > 0 else 0.0
        delivered_total += served
        relay_sum += sum((i in available for i in sink_nodes))
        if ratio < 0.75:
            low_streak += 1
        else:
            low_streak = 0
        if low_streak >= 3 and first_three == horizon + 1:
            first_three = t + 1
        for i in range(1, len(current)):
            current[i] = max(0.0, current[i] - loads[i])
    return {'expected_service_rounds': round(services, 6), 'first_three_low_proxy': first_three, 'expected_delivered': round(delivered_total, 6), 'sink_relay_survival_sum': round(relay_sum, 6), 'expected_quality': round(delivered_total / max(1e-09, horizon * expected_packets), 6)}

class LifetimeAwareACO:
    """Only current battery and completed traffic history enter choose()."""

    def __init__(self, seed: int, config: LifetimeConfig | None=None):
        self.seed = int(seed)
        self.config = config or LifetimeConfig()
        self.pheromone = defaultdict(lambda: 1.0)
        self.relay_pressure = defaultdict(float)
        self.last_accept = -10 ** 9

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset()):
        cfg = self.config
        empty = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'no_guarded_candidate'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**empty, 'reason': 'invalid_baseline'})
        if round_idx - self.last_accept <= cfg.cooldown_rounds:
            return (baseline, {**empty, 'reason': 'cooldown'})
        before = load_balance_metrics(net, baseline, battery, history, model, calibration)
        before_life = projected_service(net, baseline, battery, history, cfg.horizon_rounds)
        rates = observed_rates(history, len(battery))
        relay_importance = critical_relay_scores(net, battery)
        rng = random.Random(self.seed * 1000003 + round_idx * 7643 + 7600171)
        seen = {tuple(sorted(baseline.items()))}
        candidates = []
        loads = before['loads']
        for iteration in range(cfg.iterations):
            for ant in range(cfg.ants):
                strength = cfg.penalty_strengths[(iteration * cfg.ants + ant) % len(cfg.penalty_strengths)]
                tree = _weighted_candidate(net, battery, loads, relay_importance, self.relay_pressure, self.pheromone, rng, strength, 0.08 + 0.06 * (ant % 3))
                signature = tuple(sorted(tree.items()))
                if signature in seen:
                    continue
                seen.add(signature)
                metrics = load_balance_metrics(net, tree, battery, history, model, calibration)
                if metrics['valid'] and metrics['reachable'] == before['reachable']:
                    candidates.append((tree, metrics))
            for edge in list(self.pheromone):
                self.pheromone[edge] = max(0.2, self.pheromone[edge] * (1 - cfg.pheromone_evaporation))
            leaders = sorted(candidates, key=lambda x: (-x[1]['sink_lifetime_proxy'], -x[1]['network_lifetime_proxy'], x[1]['total_mj_round']))[:3]
            for tree, m in leaders:
                bonus = 0.09 * min(3.0, m['sink_lifetime_proxy'] / max(1e-06, before['sink_lifetime_proxy']))
                for edge in tree.items():
                    self.pheromone[edge] += bonus
            if leaders:
                loads = leaders[0][1]['loads']
        viable = []
        for tree, m in candidates:
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if not changed:
                continue
            guard = m['total_mj_round'] <= before['total_mj_round'] * (1 + cfg.max_round_energy_increase) and m['forecast_mj_5round'] <= before['forecast_mj_5round'] * (1 + cfg.max_forecast_increase) and (m['min_upper_reserve'] >= before['min_upper_reserve'] - cfg.max_reserve_loss) and (m['worst_pressure'] <= before['worst_pressure'] + cfg.max_pressure_increase)
            if not guard:
                continue
            projection = projected_service(net, tree, battery, history, cfg.horizon_rounds)
            service_gain = (projection['expected_service_rounds'] - before_life['expected_service_rounds']) / max(1.0, before_life['expected_service_rounds'])
            delivered_gain = (projection['expected_delivered'] - before_life['expected_delivered']) / max(1.0, before_life['expected_delivered'])
            energy_gain = 1.0 - m['total_mj_round'] / max(1e-09, before['total_mj_round'])
            sink_gain = m['sink_lifetime_proxy'] / max(1e-09, before['sink_lifetime_proxy']) - 1.0
            network_gain = m['network_lifetime_proxy'] / max(1e-09, before['network_lifetime_proxy']) - 1.0
            if projection['expected_service_rounds'] < cfg.min_projected_service_ratio * before_life['expected_service_rounds']:
                continue
            useful = service_gain >= cfg.min_proxy_service_gain and delivered_gain >= -0.001 or (energy_gain >= cfg.min_energy_gain and sink_gain >= -0.005 and (network_gain >= -0.025)) or (sink_gain >= cfg.min_sink_proxy_gain and network_gain >= -0.012 and (energy_gain >= -0.012))
            if useful:
                score = 0.52 * service_gain + 0.2 * delivered_gain + 0.14 * sink_gain + 0.09 * network_gain + 0.05 * energy_gain
                viable.append((score, -changed, tree, m, projection, changed))
        if not viable:
            return (baseline, {**empty, 'alternatives': len(candidates)})
        _, _, tree, m, projection, changed = max(viable, key=lambda z: (z[0], z[1]))
        after_loads = energy_from_rates(net, tree, rates)
        for relay in sink_neighbors(net):
            self.relay_pressure[relay] = 0.8 * self.relay_pressure[relay] + 0.2 * after_loads[relay] / max(0.15, battery[relay])
        self.last_accept = round_idx
        return (tree, {'accepted': True, 'changed_nodes': changed, 'alternatives': len(candidates), 'pareto_candidates': len(viable), 'reason': 'lifetime_aware_relay_rotation', 'predicted_service_gain': round(projection['expected_service_rounds'] - before_life['expected_service_rounds'], 6), 'predicted_energy_delta': round(m['total_mj_round'] - before['total_mj_round'], 6)})
