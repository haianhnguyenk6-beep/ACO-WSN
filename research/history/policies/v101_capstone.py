"""V101: causal capstone policy, with packet-feasibility veto and energy/coverage Pareto routing.

This is a synthetic simulator policy. There is NO guarantee that a routing
change preferred by the proxy improves real packet delivery or network lifetime.
No latent sleeping-source demands or future relay failure schedule are passed in.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict
from math import sqrt
from v100_joint_final import JointFinalACO, JointFinalConfig, route_proxy
from v93_coverage import sensing_masks
from v69_data import source_paths
from v68_core import edge_tx, RX
from v73_faults import check_rooted_repair

@dataclass(frozen=True)
class CapstoneConfig(JointFinalConfig):
    max_local_candidates: int = 11
    route_cooldown: int = 4
    minimum_rewire_energy_gain: float = 0.00065
    max_joint_energy_ratio: float = 0.99935
    max_critical_relay_pressure_ratio: float = 1.002
    max_connected_area_loss: float = 0.0
    max_projection_area_loss: float = 0.0
    active_source_path_overhead: float = 0.04
    require_packet_feasibility_nondegrade: bool = True
    max_shortfall_uncertainty: float = 0.045
    safe_duty_service_floor: float = 0.92
    safe_duty_window: int = 5
    sleep_nominee_source_rate_cap: float = 0.15
    max_coord_suppression: float = 0.008
    max_forecast_suppression: float = 0.008
    max_round_duty_fraction: float = 0.06
    energy_min_net_reward_mj: float = 0.008

def one_source_debit(net, tree, source):
    paths = source_paths(net, tree)
    if source not in paths:
        return None
    debit = defaultdict(float)
    for u, v in paths[source]:
        debit[u] += edge_tx(net.edges[u][v])
        if v:
            debit[v] += RX
    return debit

def path_safety(net, battery, baseline, candidate, awake, rates, overhead=0.04):
    """At current observed battery, never make previously feasible source impossible.

    A source with *previously observed* nonzero rate must not have a much more
    expensive path in the candidate. No future packet offers are considered.
    """
    for i in awake:
        base = one_source_debit(net, baseline, i)
        test = one_source_debit(net, candidate, i)
        if base is None and test is None:
            continue
        if base is not None and test is None:
            return False
        if base is None:
            continue
        base_ok = all((battery[node] + 1e-12 >= debit for node, debit in base.items()))
        if base_ok and (not all((battery[node] + 1e-12 >= debit for node, debit in test.items()))):
            return False
        if rates[i] > 0.02 and sum(test.values()) > sum(base.values()) * (1.0 + overhead) + 1e-10:
            return False
    return True

class CapstoneSafeACO(JointFinalACO):
    """Work from the inherited ACO; veto unsafe rewires and attempt safe local alternatives."""

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or CapstoneConfig(), *risks)
        self.v101_vetoed_routes = 0
        self.v101_accepted_routes = 0
        self.v101_evaluated_candidates = 0
        self.v101_duty_veto_rounds = 0
        self.v101_awake_only_guards = 0
        self.v101_accept_log = []

    def guard_duty(self, net, battery, tree, history, proposed_awake, already_counted=False):
        alive = {i for i in range(1, len(battery)) if battery[i] > 1e-12}
        self._init_estimates(history, len(battery))
        rates = self.forecast_rates(alive)
        recent = list(self.observed_service[-self.config.safe_duty_window:])
        mean = sum(recent) / len(recent) if recent else 0.0
        variation = sqrt(sum(((q - mean) ** 2 for q in recent)) / len(recent)) if len(recent) >= 2 else 0.0
        uncertain = len(recent) < self.config.safe_duty_window or min(recent) < self.config.safe_duty_service_floor or mean - variation < self.config.safe_duty_service_floor or (self._duty_round - self.last_fault_round <= self.config.qos_wake_after_fault)
        proposal = set(proposed_awake) & alive
        if uncertain:
            proposal = alive
        else:
            proposal |= {i for i in alive if rates.get(i, 0.0) > self.config.sleep_nominee_source_rate_cap}
        restricted = len(proposal - set(proposed_awake))
        if restricted:
            self.v101_duty_veto_rounds += 1
        if uncertain:
            self.v101_awake_only_guards += 1
        awake, info = super().guard_duty(net, battery, tree, history, proposal, already_counted)
        info.update({'v101_duty_veto': uncertain, 'v101_duty_restored': restricted, 'v101_duty_guards_total': self.v101_awake_only_guards, 'v101_policy_inputs': 'past awake source samples, observed QoS, battery, observed faults'})
        return (awake, info)

    def choose_guarded(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        before = {'pheromone': dict(self.pheromone), 'last_accept': self.last_accept, 'accepts': self.v100_route_accepts, 'joint_evals': self.v100_joint_candidates, 'loglen': len(self.v100_joint_accepted)}
        tree, info, awake = super().choose_guarded(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        awake = frozenset(awake)
        masks, denom = sensing_masks(net)
        rates_map = self.forecast_rates(set(range(1, len(battery))))
        rates = [0.0] + [rates_map.get(i, 0.0) for i in range(1, len(battery))]
        b = route_proxy(net, battery, baseline, awake, rates, masks, denom)

        def admissible(candidate):
            if candidate == baseline or not check_rooted_repair(net, candidate, battery):
                return (False, None, 0.0)
            a = route_proxy(net, battery, candidate, awake, rates, masks, denom)
            gain = (b['total_mj_round'] - a['total_mj_round']) / max(b['total_mj_round'], 1e-12)
            safe = gain >= self.config.minimum_rewire_energy_gain and a['total_mj_round'] <= b['total_mj_round'] * self.config.max_joint_energy_ratio and (a['peak_pressure'] <= b['peak_pressure'] * self.config.max_critical_relay_pressure_ratio + 1e-10) and (a['connected_coverage'] + 1e-10 >= b['connected_coverage']) and (a['projected_rooted_coverage'] + 1e-10 >= b['projected_rooted_coverage']) and path_safety(net, battery, baseline, candidate, awake, rates, self.config.active_source_path_overhead)
            return (safe, a, gain)
        if info['accepted']:
            safe, a, gain = admissible(tree)
            if safe:
                self.v101_accepted_routes += 1
                self.v101_accept_log.append({'round': round_idx, 'energy_gain': round(gain, 7), 'origin': 'inherited'})
                return (tree, {**info, 'v101_safe_route': True, 'v101_predicted_gain': round(gain, 7), 'v101_route_reason': 'accepted_safe_inherited'}, awake)
            self.pheromone = before['pheromone']
            self.last_accept = before['last_accept']
            self.v100_route_accepts = before['accepts']
            self.v100_joint_candidates = before['joint_evals']
            del self.v100_joint_accepted[before['loglen']:]
            self.v101_vetoed_routes += 1
            info = {**info, 'accepted': False, 'changed_nodes': 0, 'reason': 'v101_vetoed_inherited_route'}
            tree = baseline
        if round_idx - self.last_accept < self.config.route_cooldown:
            return (tree, {**info, 'v101_safe_route': False, 'v101_route_reason': 'cooldown'}, awake)
        possibilities = []
        for node, old in baseline.items():
            if node == 0 or battery[node] <= 1e-12:
                continue
            for parent in net.edges.get(node, {}):
                if parent == old or parent == node or (parent > 0 and battery[parent] <= 1e-12):
                    continue
                proposed = dict(baseline)
                proposed[node] = parent
                if not check_rooted_repair(net, proposed, battery):
                    continue
                heur = net.edges[node][parent] + 0.04 / max(battery[parent], 0.01) if parent else net.edges[node][parent]
                possibilities.append((heur, node, parent, proposed))
        possibilities.sort(key=lambda v: (v[0], v[1], v[2]))
        best = None
        for _, node, parent, proposed in possibilities[:self.config.max_local_candidates]:
            self.v101_evaluated_candidates += 1
            safe, a, gain = admissible(proposed)
            if not safe:
                continue
            score = gain + 0.1 * (b['peak_pressure'] - a['peak_pressure']) / max(b['peak_pressure'], 1e-09)
            if best is None or score > best[0]:
                best = (score, proposed, node, parent, gain)
        if best is None:
            return (baseline, {**info, 'accepted': False, 'changed_nodes': 0, 'v101_safe_route': False, 'v101_route_reason': 'no_admissible_joint_pareto'}, awake)
        _, proposed, node, parent, gain = best
        self.last_accept = round_idx
        for edge in list(self.pheromone):
            self.pheromone[edge] = max(0.5, self.pheromone[edge] * (1.0 - self.config.pheromone_evaporation))
        for edge in proposed.items():
            self.pheromone[edge] = min(3.0, self.pheromone.get(edge, 1.0) + self.config.pheromone_reward)
        self.v101_accepted_routes += 1
        self.v101_accept_log.append({'round': round_idx, 'node': node, 'parent': parent, 'energy_gain': round(gain, 7), 'origin': 'v101_safe_search'})
        return (proposed, {**info, 'accepted': True, 'changed_nodes': 1, 'reason': 'v101_safe_joint_route', 'v101_safe_route': True, 'v101_predicted_gain': round(gain, 7), 'v101_route_reason': 'accepted_safe_candidate'}, awake)
