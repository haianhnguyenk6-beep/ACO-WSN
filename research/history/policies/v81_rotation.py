"""V81: prospective relay-rotation screening for measured service continuity.

Candidates from inherited V75 and V80 policies are assessed with *observed*
traffic, present battery and frozen risk calibration. No future simulator
packet trace or unobserved fault schedule is accessible in choose().

All TTD, 'life' and future-service numbers are surrogate forecasts. They are
NOT formal guarantees of real WSN safety or lifetime improvements.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from v69_data import observed_rates, energy_from_rates
from v74_balancer import load_balance_metrics, sink_neighbors
from v75_scheduler import CriticalRelayScheduler, CriticalConfig, critical_relay_scores
from v77_service import envelope, robust_service_guard
from v78_recovery import choose_virtual_relays, virtual_relay_fractions, failure_guard
from v80_safe_pareto import CalibratedParetoShield, ParetoConfig, validate_calibration
from v73_faults import check_rooted_repair

@dataclass(frozen=True)
class RotationConfig:
    retry_interval: int = 3
    prediction_horizon: int = 16
    min_stress_delivered_ratio: float = 0.997
    max_stress_service_loss: float = 0.2
    max_energy_increase: float = 0.007
    min_energy_gain: float = 0.003
    min_service_round_gain: float = 0.05
    min_critical_ttd_gain: float = 0.025
    max_critical_ttd_loss: float = 0.015
    max_virtual_loss_multiplier: float = 1.0
    distress_window: int = 6
    distress_bad_rounds: int = 2
    max_distress_energy_increase: float = 0.0
    max_accepted_parent_changes: int = 16
    virtual_relays: int = 5
    max_ttd_rounds: float = 80.0

def critical_ttd(net, tree, battery, history, max_ttd=80.0):
    """Estimate bottleneck lifetime of active important near-sink forwarders.

    A physically connected but idle backup is not a bottleneck in a specific
    routing tree. The same importance/physical nodes are assessed on both trees.
    """
    if not check_rooted_repair(net, tree, battery):
        return 0.0
    loads = energy_from_rates(net, tree, observed_rates(history, len(battery)))
    scores = critical_relay_scores(net, battery)
    sink = set(sink_neighbors(net))
    relay_nodes = set(tree.values()) - {0}
    active = [i for i in scores if i in relay_nodes and loads[i] > 1e-09]
    if not active:
        return max_ttd
    ranked = sorted(active, key=lambda i: (i not in sink, -scores.get(i, 1.0), i))
    sample = ranked[:max(2, min(5, len(ranked)))]
    return min(max_ttd, min((battery[i] / loads[i] for i in sample)))

class RiskConstrainedRelayRotation:
    """Two-proposer V81; all stateful rejections are restored before next round."""

    def __init__(self, seed, config=None, risk_calibration=None):
        validate_calibration(risk_calibration)
        self.config = config or RotationConfig()
        self.risk = risk_calibration.copy()
        self.sources = {'v75': CriticalRelayScheduler(seed, CriticalConfig()), 'v80': CalibratedParetoShield(seed, ParetoConfig(), risk_calibration)}
        self.stats = {'accepted': 0, 'reject_service': 0, 'reject_risk': 0, 'reject_gain': 0}

    @staticmethod
    def _snapshot(planner):
        if isinstance(planner, CriticalRelayScheduler):
            return ('v75', planner.last_accepted_round, dict(planner.past_usage))
        return ('v80', planner.inner.generator.last_accept, dict(planner.inner.generator.relay_usage), planner.stats.copy(), planner.inner.stats.copy())

    @staticmethod
    def _restore(planner, snap):
        if snap[0] == 'v75':
            planner.last_accepted_round = snap[1]
            planner.past_usage.clear()
            planner.past_usage.update(snap[2])
        else:
            planner.inner.generator.last_accept = snap[1]
            planner.inner.generator.relay_usage.clear()
            planner.inner.generator.relay_usage.update(snap[2])
            planner.stats.clear()
            planner.stats.update(snap[3])
            planner.inner.stats.clear()
            planner.inner.stats.update(snap[4])

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        empty = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'v81_no_safe_rotation'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**empty, 'reason': 'invalid_baseline'})
        base = load_balance_metrics(net, baseline, battery, history, model, calibration)
        base_env = envelope(net, baseline, battery, history, cfg.prediction_horizon)
        base_ttd = critical_ttd(net, baseline, battery, history, cfg.max_ttd_rounds)
        trailing_bad = 0
        for quality in reversed(service_history[-cfg.distress_window:]):
            if quality < 0.75:
                trailing_bad += 1
            else:
                break
        distress = trailing_bad >= cfg.distress_bad_rounds
        proposed = []
        snapshots = {}
        n_alternatives = 0
        for name, planner in self.sources.items():
            snapshots[name] = self._snapshot(planner)
            if name == 'v75':
                tree, info = planner.choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults)
            else:
                tree, info = planner.choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
            n_alternatives += int(info.get('alternatives', 0))
            if info.get('accepted') and tree != baseline:
                proposed.append((name, tree, info))
        qualified = []
        r_reject = 0
        s_reject = 0
        g_reject = 0
        for name, tree, info in proposed:
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if not 0 < changed <= cfg.max_accepted_parent_changes:
                continue
            if not check_rooted_repair(net, tree, battery):
                continue
            other = load_balance_metrics(net, tree, battery, history, model, calibration)
            alt_env = envelope(net, tree, battery, history, cfg.prediction_horizon)
            safe, min_ratio, max_service_loss = robust_service_guard(base_env, alt_env, cfg)
            if not safe:
                s_reject += 1
                continue
            focused = choose_virtual_relays(net, battery, baseline, tree, cfg.virtual_relays)
            virtual_base = virtual_relay_fractions(net, baseline, battery, history, focused)
            virtual_alt = virtual_relay_fractions(net, tree, battery, history, focused)
            virtual_ok, virtual_loss = failure_guard(virtual_base, virtual_alt, cfg.max_virtual_loss_multiplier * self.risk['max_virtual_loss'])
            if not virtual_ok:
                r_reject += 1
                continue
            energy_gain = 1 - other['total_mj_round'] / max(1e-12, base['total_mj_round'])
            ttd = critical_ttd(net, tree, battery, history, cfg.max_ttd_rounds)
            ttd_gain = ttd / max(1e-06, base_ttd) - 1
            service_gain = alt_env['observed']['service_rounds'] - base_env['observed']['service_rounds']
            max_penalty = cfg.max_distress_energy_increase if distress else cfg.max_energy_increase
            if energy_gain < -max_penalty or ttd_gain < -cfg.max_critical_ttd_loss or (distress and service_gain < 0):
                g_reject += 1
                continue
            useful = service_gain >= cfg.min_service_round_gain or ttd_gain >= cfg.min_critical_ttd_gain or energy_gain >= cfg.min_energy_gain
            if not useful:
                g_reject += 1
                continue
            score = 0.65 * service_gain + 0.25 * min(0.3, ttd_gain) + 0.1 * energy_gain - 0.0001 * changed
            qualified.append((score, -changed, name, tree, info, {'predicted_service_gain_rounds': round(service_gain, 6), 'predicted_critical_ttd_before': round(base_ttd, 6), 'predicted_critical_ttd_after': round(ttd, 6), 'predicted_critical_ttd_gain': round(ttd_gain, 6), 'predicted_energy_gain': round(energy_gain, 6), 'worst_virtual_fraction_loss': round(max(0.0, virtual_loss), 6), 'min_stress_delivery_ratio': round(min_ratio, 6), 'max_stress_service_loss': round(max_service_loss, 6), 'observed_service_distress': distress, 'source_proposer': name}))
        if qualified:
            _, _, winner, tree, info, diag = max(qualified, key=lambda x: (x[0], x[1], x[2]))
            self.stats['accepted'] += 1
            for key, planner in self.sources.items():
                if key != winner:
                    self._restore(planner, snapshots[key])
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            return (tree, {**info, **diag, 'accepted': True, 'changed_nodes': changed, 'reason': 'v81_risk_limited_relay_rotation', 'alternatives': n_alternatives, 'pareto_candidates': len(qualified)})
        for key, planner in self.sources.items():
            self._restore(planner, snapshots[key])
        self.stats['reject_service'] += s_reject
        self.stats['reject_risk'] += r_reject
        self.stats['reject_gain'] += g_reject
        return (baseline, {**empty, 'alternatives': n_alternatives, 'rejected_service': s_reject, 'rejected_risk': r_reject, 'rejected_gain': g_reject, 'trailing_low_service': trailing_bad, 'predicted_critical_ttd_before': round(base_ttd, 6)})
