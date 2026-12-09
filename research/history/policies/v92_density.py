"""V92 fixed-area WSN, matched aggregate-load stress regime and causal density guard.

Distinguish geometric density from traffic offered per node. No battery capacity is
increased simply because the network has more sensors. Synthetic radio model only.
"""
from __future__ import annotations
from dataclasses import dataclass
from copy import deepcopy
import math, random
from v68_core import make_network, Network
from v91_generalization import GeneralizationConfig, GeneralizationAwareACO
from v90_lifetime import relay_pressure
from v88_energy_service import stress_energy_ratios
from v69_data import observed_rates, energy_from_rates
from v73_faults import check_rooted_repair
AREA_SIDE = 4.0
RADIO_RADIUS = 1.54
LOAD_REGIMES = ('per_sensor', 'aggregate_matched')

def fixed_area_network(seed: int, side: int, area_side: float=AREA_SIDE) -> Network:
    if side not in (4, 5, 6, 7) or area_side <= 0:
        raise ValueError('Unsupported geometry')
    net = make_network(seed, side)
    factor = area_side / (side - 1)
    coords = [((x - (side - 1) / 2) * factor, (y - (side - 1) / 2) * factor) for x, y in net.coords]
    if side % 2 == 0:
        j = min(range(1, len(coords)), key=lambda k: (coords[k][0] ** 2 + coords[k][1] ** 2, k))
        coords[0], coords[j] = (coords[j], coords[0])
    edges = {i: {} for i in range(len(coords))}
    for i, (x, y) in enumerate(coords):
        for j, (xx, yy) in enumerate(coords):
            d = math.hypot(x - xx, y - yy)
            if i != j and d <= RADIO_RADIUS:
                edges[i][j] = d
    return Network(coords, edges, net.batteries)

def load_factor(side: int, regime: str) -> float:
    if side not in (4, 5, 6, 7) or regime not in LOAD_REGIMES:
        raise ValueError('Unknown density/load regime')
    return 1.0 if regime == 'per_sensor' else 15.0 / (side * side - 1)

def balanced_attempt_trace(trace: list[list[int]], seed: int, side: int, regime: str) -> list[list[int]]:
    """Deterministic independent thinning: average TOTAL attempts held comparable.

    The output is a private simulator trace; the policy sees only completed rows.
    A given network + regime + seed yields identical exogenous attempts for all arms.
    """
    factor = load_factor(side, regime)
    if regime == 'per_sensor':
        return [r[:] for r in trace]
    rng = random.Random(620000123 + seed * 101 + side * 1009)
    return [[0] + [int(bool(x) and rng.random() < factor) for x in row[1:]] for row in trace]

def geometry_diagnostics(net: Network) -> dict:
    d = [math.hypot(*xy) for xy in net.coords]
    return {'nodes': len(net.coords), 'area_side': AREA_SIDE, 'radio_radius': RADIO_RADIUS, 'sink_offset': round(d[0], 5), 'mean_degree': round(sum(map(len, net.edges.values())) / len(net.coords), 5)}

@dataclass(frozen=True)
class DensityConfig(GeneralizationConfig):
    max_relative_pressure_growth: float = 0.06
    max_stress_energy_growth: float = 1.004
    min_service_premium_for_pressure: float = 0.11
    max_cv_growth: float = 0.09
    max_normalized_energy_growth: float = 0.005
    max_critical_relay_load_growth: float = 0.075

class DensityNormalizedACO(GeneralizationAwareACO):
    """Extra density-aware route admission; reverts ALL proposer side effects on reject."""

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or DensityConfig(), *risks)

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        old = (deepcopy(self.pheromone), self.last_accept, self.stats.copy())
        route, info = super().choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        if not info['accepted']:
            return (route, info)
        n = len(battery) - 1
        a = relay_pressure(net, baseline, battery, history)
        b = relay_pressure(net, route, battery, history)
        rate = observed_rates(history, len(battery))
        ea = energy_from_rates(net, baseline, rate)
        eb = energy_from_rates(net, route, rate)
        demand = max(1e-12, sum(rate[1:]))
        normal_base = sum(ea[1:]) / demand
        normal_alt = sum(eb[1:]) / demand
        ratio = normal_alt / max(1e-12, normal_base)
        cv_growth = b['load_cv'] - a['load_cv']
        max_growth = (b['maximum'] - a['maximum']) / max(1e-12, a['maximum'])
        premium = float(info.get('predicted_service_gain_rounds') or 0.0)
        cfg = self.config
        safe = check_rooted_repair(net, route, battery) and ratio <= 1.0 + cfg.max_normalized_energy_growth and (cv_growth <= cfg.max_cv_growth) and (max_growth <= cfg.max_critical_relay_load_growth or (premium >= cfg.min_service_premium_for_pressure and ratio <= 1.0))
        diag = {'v92_density_nodes': n, 'v92_normalized_energy_ratio': round(ratio, 7), 'v92_cv_delta': round(cv_growth, 7), 'v92_peak_pressure_growth': round(max_growth, 7), 'v92_guard_pass': bool(safe)}
        if safe:
            return (route, {**info, **diag})
        self.pheromone, self.last_accept, self.stats = old
        return (baseline, {'accepted': False, 'changed_nodes': 0, 'alternatives': info.get('alternatives', 0), 'pareto_candidates': info.get('pareto_candidates', 0), 'reason': 'v92_density_energy_guard', **diag})
