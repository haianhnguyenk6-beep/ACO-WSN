"""V100: causal coverage/connectivity + route/duty Pareto arbiter.

Joint objective uses (1) inherited V99 admitted awake set, (2) rooted
one-edge parent alternatives, (3) completed, awake-only source traffic,
(4) energy per round, critical relay battery stress, and sink-linked sensed
area.  ACO pheromone is updated ONLY for an accepted physical rewire.  The
controller does not access the hidden packet trace or future fault schedule.
This is a synthetic WSN research demonstration, not an RF/hardware guarantee.
"""
from __future__ import annotations
from dataclasses import dataclass
from v99_energy_qos import EnergyBudgetQoSACO, EnergyQoSConfig
from v93_coverage import sensing_masks, coverage_of, rooted_alive_nodes, predict_connected_coverage
from v94_activation import activation_footprint, SENSING_COST_MJ
from v69_data import energy_from_rates, observed_rates
from v73_faults import check_rooted_repair

@dataclass(frozen=True)
class JointFinalConfig(EnergyQoSConfig):
    max_local_candidates: int = 14
    minimum_rewire_energy_gain: float = 0.00015
    max_joint_energy_ratio: float = 0.99985
    max_connected_area_loss: float = 1e-05
    max_projection_area_loss: float = 0.0001
    max_critical_relay_pressure_ratio: float = 1.015
    route_cooldown: int = 3
    maximum_parent_changes: int = 1
    min_awake_source_fraction: float = 0.98
    service_energy_weight: float = 0.48
    critical_pressure_weight: float = 0.09
    pheromone_rank_weight: float = 0.006

def route_proxy(net, battery, tree, awake, rates, masks, denom, forecast_horizon=6):
    use = [rates[i] if i in awake else 0.0 for i in range(len(battery))]
    costs = energy_from_rates(net, tree, use)
    total = sum(costs[1:]) + SENSING_COST_MJ * len(awake)
    rooted = rooted_alive_nodes(net, tree, battery)
    sensed, connected = activation_footprint(masks, denom, awake, rooted)
    peak = max((costs[i] / max(battery[i], 1e-08) for i in range(1, len(battery)) if battery[i] > 1e-12), default=0.0)
    projected = predict_connected_coverage(net, masks, denom, battery, tree, use, forecast_horizon)
    return {'total_mj_round': total, 'peak_pressure': peak, 'sensing_coverage': sensed, 'connected_coverage': connected, 'projected_rooted_coverage': projected}

class JointFinalACO(EnergyBudgetQoSACO):
    """Inherited ACO + new local Pareto search after duty and QoS shields."""

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or JointFinalConfig(), *risks)
        self.v100_route_accepts = 0
        self.v100_joint_candidates = 0
        self.v100_joint_accepted = []
        self.v100_recent_guard = []

    def choose_guarded(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        route, info, awake = super().choose_guarded(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        if info['accepted']:
            info = {**info, 'v100_joint_parent_rewire': False, 'v100_joint_reason': 'inherited_route'}
            return (route, info, awake)
        awake = set(awake)
        masks, denom = sensing_masks(net)
        rates = observed_rates(history, len(battery))
        src_rates = self.forecast_rates(set((i for i in range(1, len(battery)) if battery[i] > 1e-12)))
        src = [0.0] + [src_rates.get(i, 0.0) for i in range(1, len(battery))]
        base = route_proxy(net, battery, baseline, awake, src, masks, denom)
        if round_idx - self.last_accept < self.config.route_cooldown or not awake:
            info = {**info, 'v100_joint_parent_rewire': False, 'v100_joint_reason': 'cooldown_or_no_sources'}
            return (route, info, frozenset(awake))
        candidate_edges = []
        for i in sorted(baseline):
            if i <= 0 or battery[i] <= 1e-12:
                continue
            for parent in sorted(net.edges.get(i, {})):
                if parent == i or parent == baseline[i] or (parent and battery[parent] <= 1e-12):
                    continue
                cost = net.edges[i][parent]
                pher = self.pheromone.get((i, parent), 1.0)
                score = cost / max(0.5, pher) ** 0.1 + 0.003 / (battery[parent] + 0.01) if parent else cost - 0.002
                candidate_edges.append((score, i, parent))
        candidate_edges.sort()
        top = candidate_edges[:self.config.max_local_candidates]
        chosen = None
        best = 0.0
        evaluated = 0
        for _, i, parent in top:
            proposed = dict(baseline)
            proposed[i] = parent
            if not check_rooted_repair(net, proposed, battery):
                continue
            evaluated += 1
            current = route_proxy(net, battery, proposed, awake, src, masks, denom)
            gain = (base['total_mj_round'] - current['total_mj_round']) / max(1e-12, base['total_mj_round'])
            energy_ok = gain >= self.config.minimum_rewire_energy_gain and current['total_mj_round'] <= self.config.max_joint_energy_ratio * base['total_mj_round']
            coverage_ok = current['connected_coverage'] + 1e-09 >= base['connected_coverage'] - self.config.max_connected_area_loss and current['projected_rooted_coverage'] + 1e-09 >= base['projected_rooted_coverage'] - self.config.max_projection_area_loss
            pressure_ok = current['peak_pressure'] <= base['peak_pressure'] * self.config.max_critical_relay_pressure_ratio + 1e-09
            if not (energy_ok and coverage_ok and pressure_ok):
                continue
            critical_gain = (base['peak_pressure'] - current['peak_pressure']) / max(1e-09, base['peak_pressure'])
            score = self.config.service_energy_weight * gain + self.config.critical_pressure_weight * critical_gain + self.config.pheromone_rank_weight * (self.pheromone.get((i, parent), 1.0) - 1.0)
            if chosen is None or score > best:
                chosen = (proposed, i, parent, gain, current)
                best = score
        self.v100_joint_candidates += evaluated
        if chosen is None:
            info = {**info, 'v100_joint_parent_rewire': False, 'v100_joint_candidates': evaluated, 'v100_joint_reason': 'pareto_no_admissible_route'}
            return (route, info, frozenset(awake))
        proposed, i, parent, gain, detail = chosen
        self.last_accept = round_idx
        for edge in list(self.pheromone):
            self.pheromone[edge] = max(0.5, self.pheromone[edge] * (1.0 - self.config.pheromone_evaporation))
        for edge in proposed.items():
            self.pheromone[edge] = min(3.0, self.pheromone.get(edge, 1.0) + self.config.pheromone_reward)
        self.v100_route_accepts += 1
        self.v100_joint_accepted.append({'round': round_idx, 'node': i, 'parent': parent, 'predicted_energy_gain_fraction': round(gain, 7), 'connected_coverage': detail['connected_coverage']})
        info = {**info, 'accepted': True, 'changed_nodes': 1, 'reason': 'v100_joint_pareto_route', 'v100_joint_parent_rewire': True, 'v100_joint_candidates': evaluated, 'v100_predicted_energy_gain': round(gain, 7), 'v100_connected_coverage': detail['connected_coverage']}
        return (proposed, info, frozenset(awake))
