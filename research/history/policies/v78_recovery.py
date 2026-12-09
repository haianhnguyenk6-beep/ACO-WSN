"""V78: risk-limited route recovery under *observed* faults and service deficit.

This is a simulator policy shield, NOT a mathematical service guarantee.
All stress scenarios are model assumptions; no hidden future trace is read.
"""
from __future__ import annotations
from dataclasses import dataclass
from v69_data import observed_rates, source_paths
from v73_faults import check_rooted_repair
from v74_balancer import sink_neighbors
from v75_scheduler import critical_relay_scores
from v77_service import ServiceConfig, ServiceConstrainedACO, envelope

@dataclass(frozen=True)
class RecoveryConfig(ServiceConfig):
    service_window: int = 6
    low_service_trigger: int = 2
    max_virtual_loss_fraction: float = 0.012
    max_virtual_loss_in_distress: float = 0.003
    min_distress_projected_gain: float = 0.005
    virtual_relays: int = 5
    strict_consecutive_bad_rounds: int = 2

def virtual_relay_fractions(net, tree, battery, history, relay_ids):
    """One-relay outage sensitivity, WITHOUT clairvoyant repair after virtual outage.

    The hypothetical relay is removed only from the projected route; future
    simulator failures are never inspected. This is a *stress proxy*.
    """
    if not check_rooted_repair(net, tree, battery):
        raise ValueError('Rooted and physically reachable routing tree required')
    rates = observed_rates(history, len(battery))
    paths = source_paths(net, tree)
    out = {}
    for relay in relay_ids:
        if relay == 0 or relay >= len(battery) or battery[relay] <= 0:
            continue
        attempts = sum((rates[i] for i in range(1, len(battery)) if i != relay and battery[i] > 1e-12))
        reachable = sum((rates[i] for i, path in paths.items() if i != relay and all((u != relay and v != relay for u, v in path))))
        out[relay] = reachable / max(1e-12, attempts)
    return out

def choose_virtual_relays(net, battery, baseline, candidate, limit=5):
    """Risk-ranked present relays, same set for baseline and candidate."""
    if limit < 1:
        raise ValueError('Must test at least one relay')
    critical = critical_relay_scores(net, battery)
    relay_nodes = {n for n in set(baseline.values()) | set(candidate.values()) if n != 0 and battery[n] > 1e-12}
    focus = set(sink_neighbors(net)) & relay_nodes
    selected = sorted(relay_nodes, key=lambda n: (n not in focus, -critical.get(n, 1.0), n))
    return tuple(selected[:limit])

def failure_guard(baseline_case, proposed_case, max_loss):
    """No tested virtual fault loses more than fixed absolute delivery fraction."""
    if baseline_case.keys() != proposed_case.keys():
        raise ValueError('Scenario mismatch')
    if not baseline_case:
        return (True, 0.0)
    worst = max((baseline_case[k] - proposed_case[k] for k in baseline_case))
    return (worst <= max_loss + 1e-12, worst)

class RobustAdaptiveRecovery:

    def __init__(self, seed, config: RecoveryConfig | None=None):
        self.config = config or RecoveryConfig()
        self.generator = ServiceConstrainedACO(seed, self.config)
        self.seed = int(seed)
        self.stats = {'evaluations': 0, 'failure_rejections': 0, 'distress_rejections': 0, 'accepted_after_observed_fault': 0}

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'invalid_baseline'})
        old_last = self.generator.last_accept
        old_usage = dict(self.generator.relay_usage)
        tree, info = self.generator.choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults)
        if not info['accepted']:
            return (baseline, info)
        self.stats['evaluations'] += 1
        relays = choose_virtual_relays(net, battery, baseline, tree, cfg.virtual_relays)
        b = virtual_relay_fractions(net, baseline, battery, history, relays)
        p = virtual_relay_fractions(net, tree, battery, history, relays)
        recent = tuple(service_history[-cfg.service_window:])
        trailing_low = 0
        for ratio in reversed(recent):
            if ratio < 0.75:
                trailing_low += 1
            else:
                break
        stressed = trailing_low >= cfg.low_service_trigger
        tolerance = cfg.max_virtual_loss_in_distress if stressed else cfg.max_virtual_loss_fraction
        safe, worst = failure_guard(b, p, tolerance)
        if not safe:
            self.stats['failure_rejections'] += 1
            return self._reject(baseline, info, old_last, old_usage, 'virtual_fault_guard_reject', worst, trailing_low)
        if stressed:
            before = envelope(net, baseline, battery, history, cfg.horizon_rounds)
            after = envelope(net, tree, battery, history, cfg.horizon_rounds)
            expected_gain = (after['observed']['service_rounds'] - before['observed']['service_rounds']) / max(1.0, before['observed']['service_rounds'])
            if expected_gain < cfg.min_distress_projected_gain:
                self.stats['distress_rejections'] += 1
                return self._reject(baseline, info, old_last, old_usage, 'observed_service_debt_guard', worst, trailing_low)
        if observed_faults:
            self.stats['accepted_after_observed_fault'] += 1
        return (tree, {**info, 'reason': 'v78_robust_recovery_approved', 'worst_virtual_fraction_loss': round(max(0.0, worst), 6), 'trailing_low_service': trailing_low, 'tested_virtual_relays': list(relays)})

    def _reject(self, baseline, info, old_last, old_usage, reason, worst, low):
        self.generator.last_accept = old_last
        self.generator.relay_usage.clear()
        self.generator.relay_usage.update(old_usage)
        return (baseline, {**info, 'accepted': False, 'changed_nodes': 0, 'reason': reason, 'worst_virtual_fraction_loss': round(max(0.0, worst), 6), 'trailing_low_service': low})
