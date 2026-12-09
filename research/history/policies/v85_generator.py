"""V85 context-aware routing candidate generation.

Generates NEW rooted route candidates directly from observed traffic, current
battery, and a seeded pheromone process. Fault schedules, holdout data and
future traffic are not inputs. The pheromone state changes only on acceptance.
This is a synthetic research heuristic, not real-world reliability assurance.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict
import heapq, random, math
from v68_core import edge_tx, RX
from v69_data import observed_rates, energy_from_rates
from v73_faults import check_rooted_repair
from v84_conditional import context_of, validate_conditional_calibration
from v77_service import envelope
from v74_balancer import load_balance_metrics
from v78_recovery import choose_virtual_relays, virtual_relay_fractions, failure_guard

@dataclass(frozen=True)
class CandidateConfig:
    retry_interval: int = 3
    proposals: int = 9
    max_evaluated: int = 5
    search_noise: float = 0.18
    pheromone_evaporation: float = 0.16
    pheromone_reward: float = 0.12
    max_changed_parents: int = 11
    horizon_rounds: int = 16
    virtual_relays: int = 5
    min_energy_saving: float = 0.0005
    min_service_gain: float = 0.5
    max_energy_increase: float = 0.003
    context_cv_cutoff: float = 0.14
    min_gap_rounds: int = 2
    max_joint_risk: float = 2.5

def context_candidates(net, battery, baseline, history, service_history, seed, round_idx, pheromone, cfg):
    """Seeded route generation with positive shortest-path costs and local repair.

    Mode-dependent relay penalty uses only prior observed traffic and battery.
    Candidate generation is independent of the V81/V82 proposer.
    """
    if not check_rooted_repair(net, baseline, battery):
        return []
    rng = random.Random(seed * 1000003 + round_idx * 7109 + 85)
    n = len(battery)
    context, cv, distress = context_of(history, service_history, cfg.context_cv_cutoff)
    rates = observed_rates(history, n)
    load = energy_from_rates(net, baseline, rates)
    active = [i for i in range(1, n) if battery[i] > 1e-12]
    items = []
    seen = {tuple(sorted(baseline.items()))}
    modes = ('energy', 'battery', 'sink', 'stable', 'explore')
    for j in range(cfg.proposals):
        mode = modes[j % len(modes)]
        dist = {0: 0.0}
        tree = {}
        pq = [(0.0, 0)]
        while pq:
            cost, u = heapq.heappop(pq)
            if cost > dist[u] + 1e-12:
                continue
            for v, d in sorted(net.edges[u].items()):
                if battery[v] <= 1e-12:
                    continue
                base = edge_tx(d) + RX
                pressure = load[u] / max(0.3, battery[u]) if u else 0.0
                relay_low = 1.0 / max(0.4, battery[u]) if u else 0.0
                stress = 1.2 if context == 'variable' or distress else 1.0
                factor = {'energy': 0.0, 'battery': 0.11, 'sink': 0.2, 'stable': 0.08, 'explore': 0.035}[mode]
                safeguard = factor * stress * pressure + (0.035 if mode in ('battery', 'sink') else 0.0) * relay_low
                tau = pheromone.get((v, u), 1.0)
                noise = 1.0 + cfg.search_noise * (rng.random() * 2.0 - 1.0)
                w = (base + safeguard) * noise / math.sqrt(max(0.5, tau))
                nd = cost + w
                if nd < dist.get(v, math.inf) - 1e-12:
                    dist[v] = nd
                    tree[v] = u
                    heapq.heappush(pq, (nd, v))
        if not check_rooted_repair(net, tree, battery):
            continue
        key = tuple(sorted(tree.items()))
        if key not in seen:
            items.append((tree, mode))
            seen.add(key)
        diffs = [i for i in tree if tree.get(i) != baseline.get(i)]
        if diffs:
            rng.shuffle(diffs)
            for sz in (1, 2, 3):
                if len(diffs) < sz:
                    continue
                proposal = baseline.copy()
                for i in diffs[:sz]:
                    proposal[i] = tree[i]
                key = tuple(sorted(proposal.items()))
                if key not in seen and check_rooted_repair(net, proposal, battery):
                    items.append((proposal, mode + '-local'))
                    seen.add(key)
    items.sort(key=lambda z: (sum((z[0].get(i) != baseline.get(i) for i in active)), z[1], tuple(sorted(z[0].items()))))
    return items

class ContextAwareACO:
    """Risk-gated candidate creation with acceptance-only pheromone updates."""

    def __init__(self, seed, config=None, context_risk=None, candidate_risk=None):
        validate_conditional_calibration(context_risk)
        self.seed = seed
        self.config = config or CandidateConfig()
        self.context_risk = context_risk
        if candidate_risk is not None and (candidate_risk.get('version') != 'V85' or not 0.5 <= candidate_risk.get('risk_scale', 0) <= 1.0):
            raise ValueError('Invalid V85 candidate calibration')
        self.risk_scale = 1.0 if candidate_risk is None else candidate_risk['risk_scale']
        self.pheromone = {}
        self.last_accept = -10000
        self.stats = {'proposals': 0, 'evaluated': 0, 'accepted': 0, 'rejected': 0}

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        empty = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'v85_no_safe_context_candidate'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**empty, 'reason': 'invalid_baseline'})
        if round_idx - self.last_accept < cfg.min_gap_rounds:
            return (baseline, {**empty, 'reason': 'v85_spacing_guard'})
        context, cv, distress = context_of(history, service_history, cfg.context_cv_cutoff)
        caps = self.context_risk['contexts'][context]
        proposals = context_candidates(net, battery, baseline, history, service_history, self.seed, round_idx, self.pheromone, cfg)
        self.stats['proposals'] += len(proposals)
        if not proposals:
            return (baseline, {**empty, 'reason': 'v85_no_alternative_generated'})
        base_e = load_balance_metrics(net, baseline, battery, history, model, calibration)['total_mj_round']
        ranked = []
        for tree, mode in proposals:
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if not 0 < changed <= cfg.max_changed_parents:
                continue
            alt = load_balance_metrics(net, tree, battery, history, model, calibration)['total_mj_round']
            gain = 1.0 - alt / max(1e-12, base_e)
            if gain < -cfg.max_energy_increase:
                continue
            ranked.append((gain, changed, tree, mode))
        ranked.sort(key=lambda x: (-x[0], x[1], x[3]))
        ranked = ranked[:cfg.max_evaluated]
        if not ranked:
            return (baseline, {**empty, 'alternatives': len(proposals), 'reason': 'v85_energy_prescreen'})
        base_env = envelope(net, baseline, battery, history, cfg.horizon_rounds)
        winners = []
        for gain, changed, tree, mode in ranked:
            self.stats['evaluated'] += 1
            alt_env = envelope(net, tree, battery, history, cfg.horizon_rounds)
            service_loss = max(0.0, max((base_env[k]['service_rounds'] - alt_env[k]['service_rounds'] for k in base_env)))
            packet_loss = max(0.0, max((1.0 - alt_env[k]['delivered'] / max(1e-12, base_env[k]['delivered']) for k in base_env)))
            service_gain = alt_env['observed']['service_rounds'] - base_env['observed']['service_rounds']
            relays = choose_virtual_relays(net, battery, baseline, tree, cfg.virtual_relays)
            before = virtual_relay_fractions(net, baseline, battery, history, relays)
            after = virtual_relay_fractions(net, tree, battery, history, relays)
            _, v_loss = failure_guard(before, after, float('inf'))
            v_loss = max(0.0, v_loss)
            vcap = caps['virtual_loss_cap'] * (0.65 if distress else 1.0) * self.risk_scale
            pcap = caps['packet_loss_cap'] * (0.65 if distress else 1.0) * self.risk_scale
            scap = caps['service_loss_cap'] * (0.65 if distress else 1.0) * self.risk_scale
            joint = v_loss / max(0.001, vcap) + packet_loss / max(0.001, pcap) + service_loss / max(0.1, scap)
            eligible = v_loss <= vcap + 1e-12 and packet_loss <= pcap + 1e-12 and (service_loss <= scap + 1e-12) and (joint <= cfg.max_joint_risk + 1e-12) and (gain >= cfg.min_energy_saving or service_gain >= cfg.min_service_gain) and (not distress or service_gain >= 0)
            if eligible:
                score = 2.0 * max(-0.01, gain) + 0.015 * service_gain - 0.12 * v_loss - 0.002 * changed
                winners.append((score, tree, mode, changed, gain, service_gain, service_loss, packet_loss, v_loss, joint))
        if not winners:
            self.stats['rejected'] += 1
            return (baseline, {**empty, 'alternatives': len(proposals), 'pareto_candidates': len(ranked), 'observed_context': context, 'reason': 'v85_context_risk_reject'})
        winners.sort(key=lambda x: (-x[0], x[3], x[2]))
        _, tree, mode, changed, gain, service_gain, sl, pl, vl, joint = winners[0]
        for e in list(self.pheromone):
            self.pheromone[e] = max(0.5, self.pheromone[e] * (1.0 - cfg.pheromone_evaporation))
        for edge in tree.items():
            self.pheromone[edge] = min(3.0, self.pheromone.get(edge, 1.0) + cfg.pheromone_reward)
        self.last_accept = round_idx
        self.stats['accepted'] += 1
        return (tree, {'accepted': True, 'changed_nodes': changed, 'alternatives': len(proposals), 'pareto_candidates': len(ranked), 'reason': 'v85_context_candidate_accepted', 'observed_context': context, 'observed_traffic_cv': round(cv, 7), 'candidate_generation_mode': mode, 'predicted_energy_gain': round(gain, 7), 'projected_observed_service_gain': round(service_gain, 7), 'projected_worst_service_loss': round(sl, 7), 'projected_worst_packet_loss': round(pl, 7), 'extra_virtual_relay_loss': round(vl, 7), 'conditional_joint_risk': round(joint, 7), 'calibrated_virtual_risk_cap': round(caps['virtual_loss_cap'], 7)})
