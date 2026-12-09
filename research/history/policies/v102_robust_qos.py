"""V102: prospective sensor wake and stress-screened ACO rewiring, frozen before validation.

Intent: fix early wake logging via real proposed asleep nodes and reject routes that
look energetically safe only under one historical traffic forecast. No hidden
future packet offers, fault schedule, or held-out performance can enter actions.
"""
from __future__ import annotations
from dataclasses import dataclass
from v101_capstone import CapstoneConfig
from copy import deepcopy
from v101_capstone import CapstoneSafeACO
from v69_data import energy_from_rates
from v77_service import stress_rates
from v93_coverage import sensing_masks, predict_connected_coverage

@dataclass(frozen=True)
class V102Config(CapstoneConfig):
    robust_route_ratio_4_5: float = 0.9995
    robust_route_ratio_6: float = 0.998
    forecast_high_demand_cap: float = 0.12
    require_stress_improvement_fraction: float = 0.75

class CausalRobustACO(CapstoneSafeACO):

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or V102Config(), *risks)
        self.v102_stress_vetoes = 0
        self.v102_early_wake_events = 0
        self.v102_stress_accepted = 0

    def guard_duty(self, net, battery, tree, history, proposed_awake, already_counted=False):
        alive = {i for i in range(1, len(battery)) if battery[i] > 1e-12}
        proposal = set(proposed_awake) & alive
        before_wakes = self.wake_interventions
        before_early = self.early_wake_rounds
        awake, info = super(CapstoneSafeACO, self).guard_duty(net, battery, tree, history, proposal, already_counted)
        recent = list(self.observed_service[-self.config.safe_duty_window:])
        mean = sum(recent) / len(recent) if recent else 0.0
        std = (sum(((x - mean) ** 2 for x in recent)) / len(recent)) ** 0.5 if len(recent) > 1 else 0.0
        fault_recent = self._duty_round - self.last_fault_round <= self.config.qos_wake_after_fault
        unstable = len(recent) < self.config.safe_duty_window or (recent and min(recent) < self.config.safe_duty_service_floor) or mean - std < self.config.safe_duty_service_floor or fault_recent
        final = set(awake)
        if unstable:
            final = alive
        else:
            forecast = self.forecast_rates(alive)
            final |= {i for i in alive if forecast.get(i, 0.0) > self.config.forecast_high_demand_cap}
        restored = final - set(awake)
        if restored:
            for i in restored:
                n = self.slept_counts.get(i, 0)
                if n <= 1:
                    self.slept_counts.pop(i, None)
                else:
                    self.slept_counts[i] = n - 1
                self.sleep_streak[i] = 0
                self.awake_streak[i] = 0
                self.sleep_debt[i] = max(0.0, self.sleep_debt.get(i, 0.0) * 0.4)
            if self.wake_interventions == before_wakes:
                self.wake_interventions += 1
            if unstable and self.early_wake_rounds == before_early:
                self.early_wake_rounds += 1
            if unstable:
                self.v102_early_wake_events += 1
        self.v101_duty_veto_rounds += bool(final - proposal)
        self.v101_awake_only_guards += bool(unstable)
        info.update({'v101_duty_veto': bool(unstable), 'v101_duty_restored': len(final - proposal), 'v101_duty_guards_total': self.v101_awake_only_guards, 'v101_policy_inputs': 'past awake source samples, observed QoS, battery, observed faults', 'v96_early_wake': self.early_wake_rounds > before_early, 'v95_woken_count': len(final - proposal), 'v95_slept_count': len(alive - final), 'v95_wake_interventions_total': self.wake_interventions})
        return (frozenset(final), info)

    def choose_guarded(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        old = (deepcopy(self.pheromone), self.last_accept, self.v101_accepted_routes, len(self.v101_accept_log), self.v100_route_accepts, len(self.v100_joint_accepted))
        tree, info, awake = super().choose_guarded(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        if not info['accepted']:
            return (tree, info, awake)
        worst = 0.0
        improved = 0
        for rates in stress_rates(history, len(battery)).values():
            active_rates = [r if i in awake else 0.0 for i, r in enumerate(rates)]
            base = sum(energy_from_rates(net, baseline, active_rates)[1:])
            alt = sum(energy_from_rates(net, tree, active_rates)[1:])
            worst = max(worst, alt / max(1e-09, base))
            improved += alt < base
        masks, denom = sensing_masks(net)
        projection_ok = all((predict_connected_coverage(net, masks, denom, battery, tree, [r if i in awake else 0.0 for i, r in enumerate(rates)], h) >= predict_connected_coverage(net, masks, denom, battery, baseline, [r if i in awake else 0.0 for i, r in enumerate(rates)], h) - 1e-07 for rates in stress_rates(history, len(battery)).values() for h in (6, 12)))
        threshold = self.config.robust_route_ratio_4_5 if len(battery) <= 26 else self.config.robust_route_ratio_6
        safe = worst <= threshold and projection_ok and (improved >= 4 * self.config.require_stress_improvement_fraction)
        if safe:
            self.v102_stress_accepted += 1
            info['v102_stress_ratio'] = round(worst, 7)
            return (tree, info, awake)
        self.pheromone = old[0]
        self.last_accept = old[1]
        self.v101_accepted_routes = old[2]
        del self.v101_accept_log[old[3]:]
        self.v100_route_accepts = old[4]
        del self.v100_joint_accepted[old[5]:]
        self.v101_vetoed_routes += 1
        self.v102_stress_vetoes += 1
        return (baseline, {**info, 'accepted': False, 'changed_nodes': 0, 'reason': 'v102_energy_coverage_stress_veto', 'v102_stress_ratio': round(worst, 7)}, awake)
