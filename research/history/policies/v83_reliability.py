"""V83: reliability-constrained screening over V82 service-stability proposals.

Only current network, current battery, completed traffic and service observations,
plus currently observed failures, may be read. Virtual failures are hypothetical
stress tests and DO NOT reveal future simulator events. Statistical claims are
limited to the synthetic topology-disjoint validation/holdout protocol.
"""
from __future__ import annotations
from dataclasses import dataclass
from statistics import mean
from v82_stability import ServiceStabilityRotation, StabilityConfig, validate_stability_risk, history_instability
from v78_recovery import choose_virtual_relays, virtual_relay_fractions, failure_guard
from v77_service import envelope
from v74_balancer import load_balance_metrics
from v73_faults import check_rooted_repair

@dataclass(frozen=True)
class ReliabilityConfig:
    retry_interval: int = 3
    virtual_relays: int = 6
    horizon_rounds: int = 16
    risk_scale: float = 1.0
    max_projected_service_loss: float = 0.1
    max_projected_packet_loss_fraction: float = 0.002
    max_projected_energy_increase: float = 0.003
    distress_cutoff: float = 0.75
    distress_recent_rounds: int = 6
    distress_min_service_gain: float = 0.015
    distress_max_virtual_loss_multiplier: float = 0.5
    max_route_parent_changes: int = 14

def validate_reliability_calibration(risk):
    if not isinstance(risk, dict):
        raise ValueError('V83 independent calibration required')
    fields = ('version', 'n_fault_topologies', 'observed_harm_rate', 'risk_rate_wilson_upper', 'max_extra_virtual_loss', 'service_loss_screen', 'packet_loss_screen')
    if any((k not in risk for k in fields)):
        raise ValueError('Incomplete V83 calibration')
    if risk['version'] != 'V83' or risk['n_fault_topologies'] < 10:
        raise ValueError('Invalid V83 population')
    for name in ('observed_harm_rate', 'risk_rate_wilson_upper', 'max_extra_virtual_loss', 'service_loss_screen', 'packet_loss_screen'):
        if not isinstance(risk[name], (int, float)) or not 0 <= risk[name] <= 1:
            raise ValueError('Invalid V83 risk value ' + name)
    if risk['max_extra_virtual_loss'] > 0.06 or risk['packet_loss_screen'] > 0.02:
        raise ValueError('Unacceptably loose reliability budget')
    return True

class ReliabilityConstrainedACO:
    """V82 proposal, V83 additional structural and projected service guards.

    Rejected V82 *accepted* candidates roll back V82 cooldown, usage counters,
    and all mutable proposer stats so rejected routes cannot cause phantom
    resource consumption or indirectly block a later valid decision.
    """

    def __init__(self, seed, config=None, v81_risk=None, v82_risk=None, v83_risk=None):
        validate_stability_risk(v82_risk)
        validate_reliability_calibration(v83_risk)
        self.config = config or ReliabilityConfig()
        self.risk = v83_risk.copy()
        self.inner = ServiceStabilityRotation(seed, StabilityConfig(), v81_risk, v82_risk)
        self.stats = {'proposed': 0, 'accepted': 0, 'reject_reliability': 0, 'reject_service': 0}

    def _snapshot(self):
        planners = self.inner.inner.sources
        return (self.inner.last_accepted_round, self.inner.stats.copy(), self.inner.inner.stats.copy(), {key: self.inner.inner._snapshot(p) for key, p in planners.items()})

    def _restore(self, snapshot):
        last, stability_stats, rotation_stats, source_snaps = snapshot
        self.inner.last_accepted_round = last
        self.inner.stats.clear()
        self.inner.stats.update(stability_stats)
        self.inner.inner.stats.clear()
        self.inner.inner.stats.update(rotation_stats)
        for key, p in self.inner.inner.sources.items():
            self.inner.inner._restore(p, source_snaps[key])

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        empty = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'v83_no_reliable_alternative'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**empty, 'reason': 'invalid_baseline'})
        snapshot = self._snapshot()
        candidate, info = self.inner.choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        if not info.get('accepted') or candidate == baseline:
            return (baseline, {**info, 'accepted': False, 'changed_nodes': 0, 'reason': 'v83_v82_proposer_' + info.get('reason', 'rejected')})
        self.stats['proposed'] += 1
        changed = sum((candidate.get(i) != baseline.get(i) for i in range(1, len(battery))))
        critical = choose_virtual_relays(net, battery, baseline, candidate, cfg.virtual_relays)
        before = virtual_relay_fractions(net, baseline, battery, history, critical)
        after = virtual_relay_fractions(net, candidate, battery, history, critical)
        _, extra_failure_loss = failure_guard(before, after, float('inf'))
        extra_failure_loss = max(0.0, extra_failure_loss)
        recent = history_instability(service_history, cfg.distress_recent_rounds, cfg.distress_cutoff)
        distressed = recent['n'] >= 3 and recent['trailing_bad'] >= 2
        risk_cap = self.risk['max_extra_virtual_loss'] * cfg.risk_scale
        if distressed:
            risk_cap *= cfg.distress_max_virtual_loss_multiplier
        be = envelope(net, baseline, battery, history, cfg.horizon_rounds)
        ce = envelope(net, candidate, battery, history, cfg.horizon_rounds)
        max_service_loss = max(0.0, max((be[k]['service_rounds'] - ce[k]['service_rounds'] for k in be)))
        max_delivery_loss = max(0.0, max((1 - ce[k]['delivered'] / max(1e-12, be[k]['delivered']) for k in be)))
        observed_gain = ce['observed']['service_rounds'] - be['observed']['service_rounds']
        bm = load_balance_metrics(net, baseline, battery, history, model, calibration)
        am = load_balance_metrics(net, candidate, battery, history, model, calibration)
        energy_gain = 1 - am['total_mj_round'] / max(1e-12, bm['total_mj_round'])
        allowed = check_rooted_repair(net, candidate, battery) and 0 < changed <= cfg.max_route_parent_changes and (extra_failure_loss <= risk_cap + 1e-12) and (max_service_loss <= min(cfg.max_projected_service_loss, self.risk['service_loss_screen']) + 1e-12) and (max_delivery_loss <= min(cfg.max_projected_packet_loss_fraction, self.risk['packet_loss_screen']) + 1e-12) and (energy_gain >= -cfg.max_projected_energy_increase) and (not distressed or observed_gain >= cfg.distress_min_service_gain)
        diag = {'virtual_relays_checked': list(critical), 'extra_virtual_relay_loss': round(extra_failure_loss, 7), 'calibrated_virtual_risk_cap': round(risk_cap, 7), 'projected_worst_service_loss': round(max_service_loss, 7), 'projected_worst_packet_loss': round(max_delivery_loss, 7), 'predicted_energy_gain': round(energy_gain, 7), 'projected_observed_service_gain': round(observed_gain, 7), 'observed_service_distress': distressed}
        if not allowed:
            self._restore(snapshot)
            self.stats['reject_reliability'] += int(extra_failure_loss > risk_cap + 1e-12)
            self.stats['reject_service'] += int(extra_failure_loss <= risk_cap + 1e-12)
            return (baseline, {**empty, **diag, 'reason': 'v83_reliability_guard_reject', 'alternatives': info.get('alternatives', 0)})
        self.stats['accepted'] += 1
        return (candidate, {**info, **diag, 'accepted': True, 'changed_nodes': changed, 'reason': 'v83_reliability_screen_approved'})
