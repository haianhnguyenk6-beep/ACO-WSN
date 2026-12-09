"""V77: Service-constrained ACO with history-only stress tests.

Predicted service is a *surrogate*, not a probability of real reliability.
No future traffic or fault schedule is visible to the policy.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict
import random
from v69_data import observed_rates, energy_from_rates, source_paths
from v74_balancer import load_balance_metrics, sink_neighbors
from v75_scheduler import critical_relay_scores, _weighted_candidate
from v73_faults import check_rooted_repair

@dataclass(frozen=True)
class ServiceConfig:
    retry_interval: int = 3
    cooldown_rounds: int = 2
    ants: int = 6
    iterations: int = 3
    horizon_rounds: int = 16
    evaporation: float = 0.18
    penalty_strengths: tuple = (0.08, 0.2, 0.4, 0.65, 1.0, 1.5)
    max_energy_ratio: float = 1.02
    max_forecast_ratio: float = 1.035
    max_reserve_loss: float = 0.03
    max_pressure_increase: float = 0.018
    min_stress_delivered_ratio: float = 0.998
    max_stress_service_loss: float = 0.2
    min_mean_energy_gain: float = 0.002
    min_service_gain: float = 0.008
    max_changed_parents: int = 16

def stress_rates(history, count):
    """Predeclared deterministic perturbations of past observed emission rates."""
    base = observed_rates(history, count)
    n = count - 1
    scenarios = {'observed': base, 'surge': [0.0] + [min(0.98, x * 1.22 + 0.025) for x in base[1:]], 'sector_a': [0.0] + [min(0.98, x * (1.29 if i % 5 in (1, 2) else 0.9)) for i, x in enumerate(base[1:], 1)], 'sector_b': [0.0] + [min(0.98, x * (1.29 if i % 5 in (3, 4) else 0.9)) for i, x in enumerate(base[1:], 1)]}
    assert len(scenarios) == 4 and all((len(r) == n + 1 for r in scenarios.values()))
    return scenarios

def project_route_service(net, tree, battery, rates, horizon):
    """Constant-rate fractional demand proxy; never reveals simulated future."""
    if not 1 <= horizon <= 60:
        raise ValueError('Invalid horizon')
    if not check_rooted_repair(net, tree, battery):
        return {'delivered': 0.0, 'service_rounds': 0.0, 'first_3low': 1, 'quality': 0.0}
    energy = energy_from_rates(net, tree, rates)
    paths = source_paths(net, tree)
    rem = [max(0.0, float(x)) for x in battery]
    wanted = sum(rates[1:])
    good = 0.0
    delivered = 0.0
    low = 0
    first3 = horizon + 1
    for t in range(horizon):
        available = {i for i in range(1, len(rem)) if rem[i] > 1e-09}
        served = 0.0
        for src, path in paths.items():
            if all((u in available and (v == 0 or v in available) for u, v in path)):
                served += rates[src]
        fraction = served / max(1e-09, wanted)
        delivered += served
        good += min(1.0, fraction / 0.75) if fraction > 0 else 0.0
        low = low + 1 if fraction < 0.75 else 0
        if low >= 3 and first3 == horizon + 1:
            first3 = t + 1
        for i in range(1, len(rem)):
            rem[i] = max(0.0, rem[i] - energy[i])
    return {'delivered': round(delivered, 6), 'service_rounds': round(good, 6), 'first_3low': first3, 'quality': round(delivered / max(1e-09, wanted * horizon), 6)}

def envelope(net, tree, battery, history, horizon):
    return {name: project_route_service(net, tree, battery, rates, horizon) for name, rates in stress_rates(history, len(battery)).items()}

def robust_service_guard(base, other, cfg):
    """Relative guard across *every* predeclared stress scenario, no tuning."""
    ratios = []
    losses = []
    for name, old in base.items():
        new = other[name]
        ratio = new['delivered'] / max(1e-09, old['delivered'])
        loss = old['service_rounds'] - new['service_rounds']
        ratios.append(ratio)
        losses.append(loss)
    allowed = all((r + 1e-12 >= cfg.min_stress_delivered_ratio for r in ratios)) and max(losses) <= cfg.max_stress_service_loss + 1e-12
    return (allowed, min(ratios), max(losses))

class ServiceConstrainedACO:
    """Generates candidate trees with pheromones; filters using service envelope."""

    def __init__(self, seed, config=None):
        self.seed = int(seed)
        self.config = config or ServiceConfig()
        self.pheromone = defaultdict(lambda: 1.0)
        self.relay_usage = defaultdict(float)
        self.last_accept = -100000

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset()):
        cfg = self.config
        info = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'service_guard_reject', 'rejected_service': 0, 'rejected_energy': 0}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**info, 'reason': 'invalid_baseline'})
        if round_idx - self.last_accept <= cfg.cooldown_rounds:
            return (baseline, {**info, 'reason': 'cooldown'})
        before = load_balance_metrics(net, baseline, battery, history, model, calibration)
        if not before['valid']:
            return (baseline, {**info, 'reason': 'invalid_metrics'})
        base_env = envelope(net, baseline, battery, history, cfg.horizon_rounds)
        critical = critical_relay_scores(net, battery)
        current_loads = before['loads']
        rng = random.Random(7700191 + self.seed * 1000003 + round_idx * 7643)
        seen = {tuple(sorted(baseline.items()))}
        candidates = []
        for iteration in range(cfg.iterations):
            for ant in range(cfg.ants):
                strength = cfg.penalty_strengths[(iteration * cfg.ants + ant) % len(cfg.penalty_strengths)]
                tree = _weighted_candidate(net, battery, current_loads, critical, self.relay_usage, self.pheromone, rng, strength, 0.07 + 0.06 * (ant % 3))
                sig = tuple(sorted(tree.items()))
                if sig in seen:
                    continue
                seen.add(sig)
                metric = load_balance_metrics(net, tree, battery, history, model, calibration)
                if metric['valid'] and metric['reachable'] == before['reachable']:
                    candidates.append((tree, metric))
            for key in list(self.pheromone):
                self.pheromone[key] = max(0.2, self.pheromone[key] * (1 - cfg.evaporation))
            leaders = sorted(candidates, key=lambda a: (a[1]['total_mj_round'], -a[1]['sink_lifetime_proxy']))[:2]
            for tree, met in leaders:
                bonus = 0.07 * min(3.0, before['total_mj_round'] / max(0.001, met['total_mj_round']))
                for edge in tree.items():
                    self.pheromone[edge] += bonus
            if leaders:
                current_loads = leaders[0][1]['loads']
        guarded = []
        for tree, met in candidates:
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if not changed or changed > cfg.max_changed_parents:
                continue
            energy_guard = met['total_mj_round'] <= cfg.max_energy_ratio * before['total_mj_round'] and met['forecast_mj_5round'] <= cfg.max_forecast_ratio * before['forecast_mj_5round'] and (met['min_upper_reserve'] >= before['min_upper_reserve'] - cfg.max_reserve_loss) and (met['worst_pressure'] <= before['worst_pressure'] + cfg.max_pressure_increase)
            if not energy_guard:
                info['rejected_energy'] += 1
                continue
            after_env = envelope(net, tree, battery, history, cfg.horizon_rounds)
            ok, worst_ratio, max_loss = robust_service_guard(base_env, after_env, cfg)
            if not ok:
                info['rejected_service'] += 1
                continue
            energy_gain = 1 - met['total_mj_round'] / max(1e-09, before['total_mj_round'])
            service_gain = (after_env['observed']['service_rounds'] - base_env['observed']['service_rounds']) / max(1.0, base_env['observed']['service_rounds'])
            sink_gain = met['sink_lifetime_proxy'] / max(1e-09, before['sink_lifetime_proxy']) - 1.0
            if energy_gain < cfg.min_mean_energy_gain and service_gain < cfg.min_service_gain:
                continue
            score = 0.5 * service_gain + 0.35 * energy_gain + 0.15 * min(0.1, sink_gain) - 0.0001 * changed
            guarded.append((score, -changed, tree, met, service_gain, energy_gain, worst_ratio, max_loss))
        info['alternatives'] = len(candidates)
        info['pareto_candidates'] = len(guarded)
        if not guarded:
            return (baseline, info)
        _, _, tree, met, service_gain, energy_gain, worst_ratio, max_loss = max(guarded, key=lambda x: (x[0], x[1]))
        self.last_accept = round_idx
        for relay in sink_neighbors(net):
            if relay < len(battery):
                self.relay_usage[relay] = 0.8 * self.relay_usage[relay] + 0.2 * met['loads'][relay] / max(0.15, battery[relay])
        changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
        return (tree, {'accepted': True, 'changed_nodes': changed, 'alternatives': len(candidates), 'pareto_candidates': len(guarded), 'reason': 'service_envelope_approved', 'rejected_service': info['rejected_service'], 'rejected_energy': info['rejected_energy'], 'min_stress_delivery_ratio': round(worst_ratio, 6), 'max_projected_service_loss': round(max_loss, 6), 'estimated_service_gain': round(service_gain, 6), 'estimated_energy_gain': round(energy_gain, 6)})
