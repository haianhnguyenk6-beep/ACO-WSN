"""V94 finite-horizon joint routing / sensing-duty selection.

Sleeping means SENSING-OFF / SOURCE-OFF, but the radio remains available for
packet forwarding. It is not a full powered-off sensor and not a physical WSN
radio power study. A withheld offered packet is explicitly counted as missed.

No future private fault schedule or packet trace enters these policy methods.
The paired evaluator charges the identical sensing cost to any awake sensor,
including V69 and V93 baseline policies. This changes the simulation physics
relative to the historical V93 checkpoint and is never directly pooled with it.
"""
from __future__ import annotations
from dataclasses import dataclass
from copy import deepcopy
from math import floor
from v93_coverage import CoverageConfig, CoverageAwareACO, sensing_masks, coverage_of, rooted_alive_nodes
from v69_data import observed_rates, energy_from_rates
from v73_faults import check_rooted_repair
SENSING_COST_MJ = 0.004

@dataclass(frozen=True)
class ActivationConfig(CoverageConfig):
    sensing_cost_mj: float = SENSING_COST_MJ
    max_sleep_fraction: float = 0.16
    min_offered_rate_fraction: float = 0.88
    min_sensing_coverage_fraction: float = 0.976
    min_connected_coverage_fraction: float = 0.976
    max_sensors_to_sleep: int = 5
    min_route_utility_gain: float = 0.0005
    score_weight_coverage: float = 3.0
    score_weight_service: float = 3.0

def activation_footprint(masks, denom, awake, rooted):
    return (coverage_of(masks, awake, denom), coverage_of(masks, set(awake) & set(rooted), denom))

def candidate_duty_plan(net, battery, tree, history, config, off_counts=None, masks=None):
    """Greedy redundant-footprint selection, maintaining hard geometric and offered-load constraints.

    off_counts are observed previous duty counts; they are copied, not mutated.
    No current-round packet attempt is observed by the policy.
    """
    masks, denom = masks if masks is not None else sensing_masks(net)
    alive = frozenset((i for i in range(1, len(battery)) if battery[i] > 1e-12))
    rooted = rooted_alive_nodes(net, tree, battery)
    base_cov, base_root = activation_footprint(masks, denom, alive, rooted)
    rates = observed_rates(history, len(battery))
    eligible = sum((rates[i] for i in alive))
    cap = min(config.max_sensors_to_sleep, floor(len(alive) * config.max_sleep_fraction))
    awake = set(alive)
    counts = off_counts or {}

    def rank(i):
        unique = base_cov - coverage_of(masks, alive - {i}, denom)
        source_load = rates[i]
        return (unique * 8 + source_load / max(0.01, eligible) + 0.004 * counts.get(i, 0), i)
    for i in sorted(alive, key=rank):
        if len(alive) - len(awake) >= cap:
            break
        proposed = awake - {i}
        cov, root = activation_footprint(masks, denom, proposed, rooted)
        offered = sum((rates[j] for j in proposed)) / max(1e-12, eligible)
        if cov + 1e-08 >= base_cov * config.min_sensing_coverage_fraction and root + 1e-08 >= base_root * config.min_connected_coverage_fraction and (offered + 1e-08 >= config.min_offered_rate_fraction):
            awake = proposed
    cov, root = activation_footprint(masks, denom, awake, rooted)
    awake_rate = sum((rates[i] for i in awake))
    active_rates = [rates[i] if i in awake else 0.0 for i in range(len(battery))]
    route_energy = sum(energy_from_rates(net, tree, active_rates)[1:])
    predicted_sensing = len(awake) * config.sensing_cost_mj
    return {'awake': frozenset(awake), 'sleeping': frozenset(alive - awake), 'sensing_coverage': cov, 'connected_coverage': root, 'reference_coverage': base_cov, 'reference_connected_coverage': base_root, 'offered_fraction': round(awake_rate / max(1e-12, eligible), 7), 'predicted_mj_round': round(route_energy + predicted_sensing, 7), 'sleep_count': len(alive - awake)}

class JointCoverageActivationACO(CoverageAwareACO):
    """Propose V93-safe routing, then jointly score each tree's duty schedule.

    Never accepts a new tree rejected by predecessor safeguards. Pareto proxy
    guards on coverage, offered service and energy; a rejected tree rolls back
    all inherited pheromone / counters.
    """

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or ActivationConfig(), *risks)
        self.slept_counts = {}

    def choose_joint(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        prev = (deepcopy(self.pheromone), self.last_accept, self.stats.copy())
        alt, info = super().choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        masks = sensing_masks(net)
        before = candidate_duty_plan(net, battery, baseline, history, self.config, self.slept_counts, masks)
        after = candidate_duty_plan(net, battery, alt, history, self.config, self.slept_counts, masks) if info['accepted'] else before
        base_score = self._score(before)
        alt_score = self._score(after)
        accepted = info['accepted'] and check_rooted_repair(net, alt, battery) and (alt_score >= base_score + self.config.min_route_utility_gain) and (after['connected_coverage'] + 1e-08 >= before['connected_coverage'] - 0.003) and (after['offered_fraction'] + 1e-08 >= before['offered_fraction'] - 0.025)
        if not accepted and info['accepted']:
            self.pheromone, self.last_accept, self.stats = prev
            info = {'accepted': False, 'changed_nodes': 0, 'reason': 'v94_joint_route_utility_guard', 'alternatives': info.get('alternatives', 0), 'pareto_candidates': info.get('pareto_candidates', 0)}
        chosen = after if accepted else before
        for i in chosen['sleeping']:
            self.slept_counts[i] = self.slept_counts.get(i, 0) + 1
        diag = {'v94_awake_nodes': len(chosen['awake']), 'v94_sleep_nodes': chosen['sleep_count'], 'v94_projected_sensing_coverage': chosen['sensing_coverage'], 'v94_projected_connected_coverage': chosen['connected_coverage'], 'v94_projected_offered_fraction': chosen['offered_fraction'], 'v94_projected_mj_round': chosen['predicted_mj_round'], 'v94_baseline_utility': round(base_score, 6), 'v94_alt_utility': round(alt_score, 6), 'v94_accepted_joint_route': bool(accepted)}
        return (alt if accepted else baseline, {**info, **diag}, chosen['awake'])

    def _score(self, p):
        c = self.config
        return c.score_weight_coverage * p['connected_coverage'] + c.score_weight_service * p['offered_fraction'] - 0.2 * p['predicted_mj_round']
