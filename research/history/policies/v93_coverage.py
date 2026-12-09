"""V93: finite-grid area coverage and risk-aware relay admission.

Synthetic binary disc sensing, 4x4 fixed area, 41x41 evaluation cells, r=0.82.
Coverage is a fraction of area-cell centers. Not RF link quality or real sensing.
Sink is excluded from coverage. Projected battery uses ONLY observed traffic.
"""
from __future__ import annotations
from dataclasses import dataclass
from copy import deepcopy
import math
from v92_density import DensityConfig, DensityNormalizedACO
from v69_data import observed_rates, energy_from_rates, source_paths
AREA_SIDE = 4.0
SENSING_RADIUS = 0.82
GRID_RESOLUTION = 41

def sensing_masks(net, resolution=GRID_RESOLUTION, radius=SENSING_RADIUS):
    if resolution < 3 or not 0 < radius <= 4:
        raise ValueError('Invalid sensing grid/radius')
    masks = []
    for k, (x, y) in enumerate(net.coords):
        bits = 0
        if k:
            for iy in range(resolution):
                yy = -AREA_SIDE / 2 + AREA_SIDE * (iy + 0.5) / resolution
                for ix in range(resolution):
                    xx = -AREA_SIDE / 2 + AREA_SIDE * (ix + 0.5) / resolution
                    if (x - xx) ** 2 + (y - yy) ** 2 <= radius * radius:
                        bits |= 1 << iy * resolution + ix
        masks.append(bits)
    return (tuple(masks), resolution * resolution)

def coverage_of(masks, active, denominator):
    bits = 0
    for i in active:
        if i > 0:
            bits |= masks[i]
    return round(bits.bit_count() / denominator, 7)

def rooted_alive_nodes(net, tree, battery):
    """A node counts as linked only if its entire selected parent chain is alive."""
    paths = source_paths(net, tree)
    return frozenset((i for i in range(1, len(battery)) if battery[i] > 1e-12 and i in paths and all((battery[u] > 1e-12 and (v == 0 or battery[v] > 1e-12) for u, v in paths[i]))))

def coverage_snapshot(net, masks, denom, battery, tree):
    active = [i for i in range(1, len(battery)) if battery[i] > 1e-12]
    rooted = rooted_alive_nodes(net, tree, battery)
    return (coverage_of(masks, active, denom), coverage_of(masks, rooted, denom))

def predict_connected_coverage(net, masks, denom, battery, tree, observed_rate, horizon):
    """Deterministic current-rate projection, not a future outcome forecast."""
    costs = energy_from_rates(net, tree, observed_rate)
    projected = [max(0.0, b - horizon * max(0.0, c)) for b, c in zip(battery, costs)]
    rooted = rooted_alive_nodes(net, tree, projected)
    return coverage_of(masks, rooted, denom)

@dataclass(frozen=True)
class CoverageConfig(DensityConfig):
    projection_horizons: tuple = (6, 12)
    max_projected_connected_coverage_loss: float = 0.009
    min_projected_coverage_gain: float = 0.001
    min_service_gain_if_equal_coverage: float = 0.075
    max_extra_energy_ratio: float = 1.004

class CoverageAwareACO(DensityNormalizedACO):
    """Add future-*surrogate* footprint guard to V92 routing policy.

    State of parent proposer is restored on rejection. No future fault or traffic
    data flows into this method. Uses current battery and completed history only.
    """

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        old = (deepcopy(self.pheromone), self.last_accept, self.stats.copy())
        alt, info = super().choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        if not info['accepted']:
            return (alt, info)
        masks, denom = sensing_masks(net)
        rates = observed_rates(history, len(battery))
        horizons = self.config.projection_horizons
        before = [predict_connected_coverage(net, masks, denom, battery, baseline, rates, h) for h in horizons]
        after = [predict_connected_coverage(net, masks, denom, battery, alt, rates, h) for h in horizons]
        min_gain = min((a - b for a, b in zip(after, before)))
        service = float(info.get('predicted_service_gain_rounds') or 0.0)
        energy_ratio = float(info.get('v92_normalized_energy_ratio') or 1.0)
        permitted = min_gain >= -self.config.max_projected_connected_coverage_loss and energy_ratio <= self.config.max_extra_energy_ratio and (min_gain >= self.config.min_projected_coverage_gain or (min_gain >= -1e-09 and service >= self.config.min_service_gain_if_equal_coverage))
        diag = {'v93_projected_connected_coverage_base': before, 'v93_projected_connected_coverage_alt': after, 'v93_min_projected_coverage_gain': round(min_gain, 7), 'v93_guard_pass': bool(permitted)}
        if permitted:
            return (alt, {**info, **diag})
        self.pheromone, self.last_accept, self.stats = old
        return (baseline, {'accepted': False, 'changed_nodes': 0, 'alternatives': info.get('alternatives', 0), 'pareto_candidates': info.get('pareto_candidates', 0), 'reason': 'v93_projected_coverage_guard', **diag})
