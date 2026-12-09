"""V105 -- causally guarded ACO rewiring and adaptive sensor duty control.

Policy inputs: observed awake-source traffic, observed service, current batteries,
current graph and already-observed faults.  No private attempted traffic/future
failures/holdout labels can enter policy decisions.

This is a *simulated* WSN and neither a formal safety proof nor evidence from
real hardware.  V69 is retained as the frozen reference during evaluation.
"""
from __future__ import annotations
from dataclasses import dataclass
from copy import deepcopy
from statistics import mean, pstdev
from v102_robust_qos import V102Config, CausalRobustACO
from v69_data import energy_from_rates
from v77_service import stress_rates
from v93_coverage import sensing_masks, predict_connected_coverage
from v73_faults import check_rooted_repair

@dataclass(frozen=True)
class V105Config(V102Config):
    min_rolling_service: float = 0.84
    high_variability_std: float = 0.19
    projected_relay_reserve_fraction: float = 0.98
    min_stress_energy_saving: float = 0.0011
    max_regret_under_stress: float = 1.0
    guard_horizons: tuple = (3, 8, 15)
    wake_if_forecast_exceeds: float = 0.075

class CausalReserveJointACO(CausalRobustACO):
    """V102 policy + observed QoS duty reserve + multi-horizon energy veto."""

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or V105Config(), *risks)
        self.v105_route_vetoes = 0
        self.v105_routes_admitted = 0
        self.v105_qos_awake_rounds = 0
        self.v105_additional_wakes = 0
        self.v105_relay_reserve_vetoes = 0
        self.v105_energy_vetoes = 0
        self.v105_route_log = []

    def guard_duty(self, net, battery, tree, history, proposed_awake, already_counted=False):
        awake, info = super().guard_duty(net, battery, tree, history, proposed_awake, already_counted)
        active = {i for i in range(1, len(battery)) if battery[i] > 1e-12}
        last = list(self.observed_service[-7:])
        unstable = len(last) < 5 or mean(last) < self.config.min_rolling_service or (len(last) > 1 and pstdev(last) > self.config.high_variability_std)
        final = set(awake)
        if unstable:
            final = active
        elif len(final) < len(active):
            forecast = self.forecast_rates(active)
            final |= {i for i in active if forecast.get(i, 0.0) >= self.config.wake_if_forecast_exceeds}
        woke = final - set(awake)
        if woke:
            for node in woke:
                n = self.slept_counts.get(node, 0)
                if n <= 1:
                    self.slept_counts.pop(node, None)
                else:
                    self.slept_counts[node] = n - 1
                self.sleep_streak[node] = 0
                self.awake_streak[node] = 0
                self.sleep_debt[node] = max(0.0, self.sleep_debt.get(node, 0.0) * 0.4)
            self.v105_additional_wakes += len(woke)
            self.wake_interventions += 1
            if unstable:
                self.early_wake_rounds += 1
        if unstable:
            self.v105_qos_awake_rounds += 1
        info.update({'v105_qos_guard': unstable, 'v105_additional_wakes': len(woke), 'v105_policy_inputs': 'past_observed_awake_sources, service, battery, observed_faults', 'v95_woken_count': info.get('v95_woken_count', 0) + len(woke), 'v95_slept_count': len(active - final), 'v96_early_wake': info.get('v96_early_wake', False) or bool(woke and unstable), 'v95_wake_interventions_total': self.wake_interventions})
        return (frozenset(final), info)

    def choose_guarded(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        route_state = (deepcopy(self.pheromone), self.last_accept, self.v100_route_accepts, len(self.v100_joint_accepted), self.v101_accepted_routes, len(self.v101_accept_log))
        tree, info, awake = super().choose_guarded(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        if not info.get('accepted'):
            return (tree, info, awake)
        if not check_rooted_repair(net, tree, battery):
            raise AssertionError('Unrooted V105 route')
        scenarios = stress_rates(history, len(battery))
        masks, total = sensing_masks(net)
        energy_ratios = []
        reserve_ok = True
        coverage_ok = True
        for rates in scenarios.values():
            rates = [r if i in awake else 0.0 for i, r in enumerate(rates)]
            base = energy_from_rates(net, baseline, rates)
            alt = energy_from_rates(net, tree, rates)
            sum_base = sum(base[1:])
            sum_alt = sum(alt[1:])
            energy_ratios.append(sum_alt / max(1e-12, sum_base))
            for i in range(1, len(battery)):
                if battery[i] <= 1e-12:
                    continue
                for horizon in self.config.guard_horizons:
                    if max(0.0, battery[i] - horizon * alt[i]) + 1e-10 < max(0.0, battery[i] - horizon * base[i]) * self.config.projected_relay_reserve_fraction:
                        reserve_ok = False
            for horizon in self.config.guard_horizons:
                if predict_connected_coverage(net, masks, total, battery, tree, rates, horizon) + 1e-09 < predict_connected_coverage(net, masks, total, battery, baseline, rates, horizon) - 1e-09:
                    coverage_ok = False
        avg = mean(energy_ratios) if energy_ratios else float('inf')
        energy_ok = avg <= 1 - self.config.min_stress_energy_saving and max(energy_ratios) <= self.config.max_regret_under_stress
        if energy_ok and reserve_ok and coverage_ok:
            self.v105_routes_admitted += 1
            self.v105_route_log.append({'round': round_idx, 'energy_ratio_avg': round(avg, 7), 'stress_max': round(max(energy_ratios), 7)})
            return (tree, {**info, 'v105_route_guard': 'accepted', 'v105_stress_energy_ratio': round(avg, 7)}, awake)
        self.pheromone = route_state[0]
        self.last_accept = route_state[1]
        self.v100_route_accepts = route_state[2]
        del self.v100_joint_accepted[route_state[3]:]
        self.v101_accepted_routes = route_state[4]
        del self.v101_accept_log[route_state[5]:]
        self.v105_route_vetoes += 1
        self.v105_relay_reserve_vetoes += not reserve_ok
        self.v105_energy_vetoes += not energy_ok
        return (baseline, {**info, 'accepted': False, 'changed_nodes': 0, 'reason': 'v105_multi_horizon_energy_coverage_veto', 'v105_route_guard': 'veto', 'v105_stress_energy_ratio': round(avg, 7), 'v105_relay_reserve_ok': reserve_ok, 'v105_coverage_ok': coverage_ok}, awake)
