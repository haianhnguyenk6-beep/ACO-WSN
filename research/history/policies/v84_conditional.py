"""V84: observed-context reliability screening over frozen V82 route proposals.

Conditional budgets are engineering heuristics fitted on SEPARATE synthetic
calibration networks. They are not calibrated per-decision statistical guarantees.
No future fault event, holdout label or future packet demand is ever passed to
choose(). A rejected proposal restores the entire V82 planner state.
"""
from __future__ import annotations
from dataclasses import dataclass
from statistics import mean, pstdev
from v83_reliability import ReliabilityConstrainedACO
from v78_recovery import choose_virtual_relays, virtual_relay_fractions, failure_guard
from v77_service import envelope
from v74_balancer import load_balance_metrics
from v73_faults import check_rooted_repair
from v82_stability import history_instability

@dataclass(frozen=True)
class ConditionalConfig:
    retry_interval: int = 3
    virtual_relays: int = 6
    horizon_rounds: int = 16
    context_cv_cutoff: float = 0.14
    service_distress_cutoff: float = 0.75
    distress_trailing_rounds: int = 2
    min_predicted_energy_saving: float = 0.001
    min_projected_service_gain: float = 0.5
    max_predicted_energy_increase: float = 0.003
    max_changed_parents: int = 14
    max_joint_risk: float = 2.3

def context_of(history, service_history=(), cutoff=0.14):
    """Only COMPLETED observations; no scenario label nor future fault schedule."""
    attempts = [sum(row[1:]) for row in history]
    cv = pstdev(attempts) / max(1.0, mean(attempts)) if len(attempts) > 1 else 0.0
    recent = history_instability(service_history, 6, 0.75)
    strained = recent['n'] >= 3 and recent['trailing_bad'] >= 2
    return ('variable' if cv > cutoff or strained else 'steady', cv, strained)

def validate_conditional_calibration(risk):
    if not isinstance(risk, dict) or risk.get('version') != 'V84':
        raise ValueError('V84 independent calibration required')
    if not isinstance(risk.get('contexts'), dict) or set(risk['contexts']) != {'steady', 'variable'}:
        raise ValueError('Both observed contexts required')
    for ctx, entry in risk['contexts'].items():
        if entry.get('n_fault_topologies', 0) < 5:
            raise ValueError('Insufficient independent fault topologies for ' + ctx)
        for name, limit in [('virtual_loss_cap', 0.09), ('packet_loss_cap', 0.02), ('service_loss_cap', 1.5), ('risk_wilson_upper', 1.0)]:
            n = entry.get(name)
            if not isinstance(n, (float, int)) or not 0 <= n <= limit:
                raise ValueError('Invalid V84 calibrated ' + name)
    return True

class ConditionalReliabilityACO(ReliabilityConstrainedACO):
    """V82 proposer + context-conditional risk gate, with rollback on rejection."""

    def __init__(self, seed, config=None, v81_risk=None, v82_risk=None, v83_risk=None, v84_risk=None):
        super().__init__(seed, None, v81_risk, v82_risk, v83_risk)
        validate_conditional_calibration(v84_risk)
        self.config = config or ConditionalConfig()
        self.conditional_risk = v84_risk.copy()
        self.stats = {'proposed': 0, 'accepted': 0, 'rejected_context': 0, 'rejected_service': 0}

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        empty = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'v84_no_approved_alternative'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**empty, 'reason': 'invalid_baseline'})
        snapshot = self._snapshot()
        tree, info = self.inner.choose(net, battery, history, baseline, model, calibration, round_idx, observed_faults, service_history)
        if not info.get('accepted') or tree == baseline:
            return (baseline, {**info, 'accepted': False, 'changed_nodes': 0, 'reason': 'v84_v82_proposer_' + info.get('reason', 'rejected')})
        self.stats['proposed'] += 1
        changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
        context, cv, distress = context_of(history, service_history, cfg.context_cv_cutoff)
        caps = self.conditional_risk['contexts'][context]
        critical = choose_virtual_relays(net, battery, baseline, tree, cfg.virtual_relays)
        before = virtual_relay_fractions(net, baseline, battery, history, critical)
        after = virtual_relay_fractions(net, tree, battery, history, critical)
        _, virtual_loss = failure_guard(before, after, float('inf'))
        virtual_loss = max(0.0, float(virtual_loss))
        base_env = envelope(net, baseline, battery, history, cfg.horizon_rounds)
        new_env = envelope(net, tree, battery, history, cfg.horizon_rounds)
        service_loss = max(0.0, max((base_env[k]['service_rounds'] - new_env[k]['service_rounds'] for k in base_env)))
        packet_loss = max(0.0, max((1.0 - new_env[k]['delivered'] / max(1e-12, base_env[k]['delivered']) for k in base_env)))
        service_gain = new_env['observed']['service_rounds'] - base_env['observed']['service_rounds']
        old = load_balance_metrics(net, baseline, battery, history, model, calibration)
        new = load_balance_metrics(net, tree, battery, history, model, calibration)
        energy_gain = 1.0 - new['total_mj_round'] / max(1e-12, old['total_mj_round'])
        virtual_cap = caps['virtual_loss_cap'] * (0.5 if distress else 1.0)
        packet_cap = caps['packet_loss_cap'] * (0.5 if distress else 1.0)
        service_cap = caps['service_loss_cap'] * (0.5 if distress else 1.0)
        joint = virtual_loss / max(0.001, virtual_cap) + packet_loss / max(0.001, packet_cap) + service_loss / max(0.1, service_cap)
        reward = energy_gain >= cfg.min_predicted_energy_saving or service_gain >= cfg.min_projected_service_gain
        allowed = check_rooted_repair(net, tree, battery) and 0 < changed <= cfg.max_changed_parents and reward and (energy_gain >= -cfg.max_predicted_energy_increase) and (virtual_loss <= virtual_cap + 1e-12) and (packet_loss <= packet_cap + 1e-12) and (service_loss <= service_cap + 1e-12) and (joint <= cfg.max_joint_risk + 1e-12) and (not distress or service_gain >= 0.0)
        diag = {'observed_context': context, 'observed_traffic_cv': round(cv, 7), 'observed_service_distress': distress, 'extra_virtual_relay_loss': round(virtual_loss, 7), 'calibrated_virtual_risk_cap': round(virtual_cap, 7), 'projected_worst_service_loss': round(service_loss, 7), 'projected_worst_packet_loss': round(packet_loss, 7), 'predicted_energy_gain': round(energy_gain, 7), 'projected_observed_service_gain': round(service_gain, 7), 'conditional_joint_risk': round(joint, 7), 'virtual_relays_checked': list(critical)}
        if not allowed:
            self._restore(snapshot)
            self.stats['rejected_context'] += 1
            return (baseline, {**empty, **diag, 'reason': 'v84_conditional_risk_reject', 'alternatives': info.get('alternatives', 0)})
        self.stats['accepted'] += 1
        return (tree, {**info, **diag, 'accepted': True, 'changed_nodes': changed, 'reason': 'v84_conditional_risk_approved'})
