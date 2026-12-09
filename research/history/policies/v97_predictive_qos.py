"""V97 causal source-demand forecasts and QoS admission above V96.

Every forecast uses awake-source observations from earlier rounds only. The
simulator owns latent packets from sleeping sensors; they are NEVER passed to
this class. Sleeping switches off sensing/source traffic only, not forwarding.
Forecast confidence is a *heuristic envelope*, not a calibrated probability.
"""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass
from math import sqrt
from v96_reactivation import SafeReactivationConfig, ServiceSafeReactivationACO

@dataclass(frozen=True)
class PredictiveQoSConfig(SafeReactivationConfig):
    demand_lookback: int = 8
    forecast_recent_weight: float = 0.46
    forecast_uncertainty_weight: float = 0.3
    demand_trend_weight: float = 0.42
    prediction_min_samples: int = 3
    max_forecast_suppression: float = 0.026
    high_source_risk_limit: float = 0.46
    qos_stability_window: int = 4
    qos_service_floor: float = 0.82
    qos_drop_guard: float = 0.065
    qos_wake_after_fault: int = 2

class PredictiveTrafficQoSACO(ServiceSafeReactivationACO):
    """Wake-only predictive shield; preserves V96's route/risk/coverage guards."""

    def __init__(self, seed, config=None, *risks):
        super().__init__(seed, config or PredictiveQoSConfig(), *risks)
        self.awake_demand_samples = {}
        self.predicted_wake_count = 0
        self.predictive_guard_rounds = 0
        self.forecast_history = []

    def forecast_rates(self, alive):
        """Risk score for a packet offer next round, based on observed history.

        Not a probabilistic confidence bound: recent windows can be biased under
        missing-at-random violations, and sleeping offers are unobservable.
        """
        current = self.estimated_rates
        if current is None:
            raise RuntimeError('Forecast requires history initialization')
        result = {}
        for i in alive:
            ewma = max(0.0, min(1.0, current[i]))
            samples = list(self.awake_demand_samples.get(i, ()))
            if len(samples) >= self.config.prediction_min_samples:
                recent = sum(samples) / len(samples)
                w = self.config.forecast_recent_weight
                estimate = (1 - w) * ewma + w * recent
                half = len(samples) // 2
                trend = max(0.0, sum(samples[half:]) / max(1, len(samples) - half) - sum(samples[:half]) / max(1, half))
                estimate += self.config.demand_trend_weight * trend
                uncertainty = self.config.forecast_uncertainty_weight * sqrt(max(1e-05, recent * (1 - recent)) / len(samples))
            else:
                estimate = ewma
                uncertainty = self.config.forecast_uncertainty_weight * sqrt(max(1e-05, ewma * (1 - ewma)) / max(1, len(samples)))
                if not samples:
                    uncertainty += 0.04
            result[i] = min(1.0, max(0.0, estimate + uncertainty))
        return result

    def guard_duty(self, net, battery, tree, history, proposed_awake, already_counted=False):
        self._init_estimates(history, len(battery))
        alive = {i for i in range(1, len(battery)) if battery[i] > 1e-12}
        forecast = self.forecast_rates(alive)
        proposed = set(proposed_awake) & alive
        recent = self.observed_service[-self.config.qos_stability_window:]
        fault_recent = self._duty_round - self.last_fault_round <= self.config.qos_wake_after_fault
        degraded = recent and (recent[-1] < self.config.qos_service_floor or (len(recent) >= 2 and max(recent[:-1]) - recent[-1] > self.config.qos_drop_guard))
        if degraded or fault_recent:
            proposed = set(alive)
        else:
            for i in tuple(alive - proposed):
                if len(self.awake_demand_samples.get(i, ())) < self.config.prediction_min_samples or forecast[i] >= self.config.high_source_risk_limit:
                    proposed.add(i)
            total = sum(forecast.values())
            withheld = sum((forecast[i] for i in alive - proposed))
            for i in sorted(alive - proposed, key=lambda i: (-forecast[i], i)):
                if withheld <= self.config.max_forecast_suppression * max(total, 1e-12) + 1e-12:
                    break
                proposed.add(i)
                withheld -= forecast[i]
        predictive_woken = len(set(proposed) - set(proposed_awake) & alive)
        awake, diag = super().guard_duty(net, battery, tree, history, proposed, already_counted)
        self.predicted_wake_count += predictive_woken
        self.predictive_guard_rounds += int(degraded or fault_recent)
        estimated_lost = sum((forecast[i] for i in alive - set(awake))) / max(1e-12, sum(forecast.values()))
        latest = {'v97_predicted_wake_count': predictive_woken, 'v97_predicted_wakes_total': self.predicted_wake_count, 'v97_forecast_suppression_fraction': round(estimated_lost, 7), 'v97_qos_proactive_wake': bool(degraded or fault_recent), 'v97_qos_guard_rounds_total': self.predictive_guard_rounds, 'v97_forecast_causal': 'past_awake_samples_only'}
        diag.update(latest)
        self.last_guard = diag
        self.forecast_history.append(round(estimated_lost, 7))
        return (awake, diag)

    def observe(self, awake, observed_row, delivered):
        assert all((observed_row[i] == 0 for i in range(1, len(observed_row)) if i not in awake))
        for i in awake:
            q = self.awake_demand_samples.setdefault(i, deque(maxlen=self.config.demand_lookback))
            q.append(observed_row[i])
        return super().observe(awake, observed_row, delivered)
