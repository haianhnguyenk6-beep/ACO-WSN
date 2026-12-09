"""V91: density-aware out-of-domain risk guard for V90 ACO.

This is NOT a learned generalization guarantee. Uses current network graph,
battery and completed traffic ONLY. Never uses future simulator events.
"""
from dataclasses import dataclass
from copy import deepcopy
from v90_lifetime import AdaptiveLifetimeACO, LifetimeBalanceConfig, relay_pressure
from v88_energy_service import stress_energy_ratios

@dataclass(frozen=True)
class GeneralizationConfig(LifetimeBalanceConfig):
    max_relative_pressure_growth: float = 0.035
    max_stress_energy_growth: float = 1.003
    min_service_premium_for_pressure: float = 0.12
    density_guard_enabled: bool = True

class GeneralizationAwareACO(AdaptiveLifetimeACO):

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or GeneralizationConfig(), *risks)

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        old = (deepcopy(self.pheromone), self.last_accept, self.stats.copy())
        chosen, info = super().choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        if not info['accepted'] or not self.config.density_guard_enabled:
            return (chosen, info)
        n = len(net.batteries)
        base = relay_pressure(net, baseline, battery, history)
        cand = relay_pressure(net, chosen, battery, history)
        pressure_growth = (cand['maximum'] - base['maximum']) / max(1e-09, base['maximum'])
        stress = stress_energy_ratios(net, baseline, chosen, history)
        peak = max(stress.values())
        service = info.get('predicted_service_gain_rounds', 0.0) or 0.0
        pressure_cap = self.config.max_relative_pressure_growth * (0.75 if n != 25 else 1.0)
        safe = peak <= self.config.max_stress_energy_growth + 1e-12 and (pressure_growth <= pressure_cap + 1e-12 or (service >= self.config.min_service_premium_for_pressure and peak <= 1.0))
        if safe:
            return (chosen, {**info, 'v91_density': n, 'v91_pressure_growth': round(pressure_growth, 7), 'v91_max_stress_energy_ratio': round(peak, 7), 'v91_guard_pass': True})
        self.pheromone, self.last_accept, self.stats = old
        return (baseline, {'accepted': False, 'changed_nodes': 0, 'alternatives': info.get('alternatives', 0), 'pareto_candidates': info.get('pareto_candidates', 0), 'reason': 'v91_density_guard', 'v91_density': n, 'v91_pressure_growth': round(pressure_growth, 7), 'v91_max_stress_energy_ratio': round(peak, 7), 'v91_guard_pass': False})
