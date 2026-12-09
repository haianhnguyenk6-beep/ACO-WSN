"""V86 prospective SERVICE-GAIN routing. Synthetic and causally history-only.

Forecasts compare hypothetical routing trees under deterministic *past-estimated*
traffic stresses, not future packets or future node failures. The policy does not
know hidden upcoming simulator events. Calibration is heuristic risk shrinkage,
not a probability guarantee on a physical radio network.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict
import heapq, math, random
from v68_core import edge_tx, RX
from v69_data import observed_rates, energy_from_rates
from v73_faults import check_rooted_repair
from v74_balancer import load_balance_metrics, sink_neighbors
from v77_service import envelope
from v78_recovery import choose_virtual_relays, virtual_relay_fractions, failure_guard
from v84_conditional import context_of, validate_conditional_calibration
from v85_generator import CandidateConfig, context_candidates

@dataclass(frozen=True)
class ServiceGainConfig(CandidateConfig):
    retry_interval: int = 4
    proposals: int = 7
    max_evaluated: int = 5
    min_energy_saving: float = 0.0004
    min_service_gain: float = 0.15
    max_service_loss_rounds: float = 0.5
    min_stress_delivery_ratio: float = 0.996
    max_extra_virtual_loss: float = 0.035
    critical_penalty: float = 0.18
    modes: int = 4
    horizon_rounds: int = 12

def recovery_candidates(net, battery, baseline, history, seed, round_idx, pheromone, cfg):
    """Construct *additional* rooted trees guided by current relay exhaustion.

    Uses only observed historical rates and currently functioning nodes; no fault
    forecast, no label lookup. Different weighting from V85's candidate generator.
    """
    n = len(battery)
    rates = observed_rates(history, n)
    base_load = energy_from_rates(net, baseline, rates)
    near_sink = sink_neighbors(net)
    out = []
    seen = {tuple(sorted(baseline.items()))}
    for mode in range(cfg.modes):
        rng = random.Random(seed * 2017 + round_idx * 9157 + mode * 97 + 86)
        distance = {0: 0.0}
        tree = {}
        queue = [(0.0, 0)]
        while queue:
            dist, u = heapq.heappop(queue)
            if dist > distance[u] + 1e-12:
                continue
            for v, edge_dist in sorted(net.edges[u].items()):
                if battery[v] <= 1e-12:
                    continue
                relay_pressure = base_load[u] / max(0.25, battery[u]) if u else 0.0
                critical = 1.5 if u in near_sink else 1.0
                low = 1.0 / max(0.5, battery[u]) if u else 0.0
                strength = (0.02, 0.07, 0.13, 0.23)[mode]
                penalty = cfg.critical_penalty * strength * critical * (relay_pressure + 0.3 * low)
                tie = 1.0 + 0.12 * (rng.random() * 2 - 1)
                tau = pheromone.get((v, u), 1.0)
                weight = (edge_tx(edge_dist) + RX + penalty) * tie / math.sqrt(max(0.5, tau))
                new = dist + weight
                if new < distance.get(v, math.inf) - 1e-12:
                    distance[v] = new
                    tree[v] = u
                    heapq.heappush(queue, (new, v))
        if not check_rooted_repair(net, tree, battery):
            continue
        key = tuple(sorted(tree.items()))
        if key not in seen:
            out.append((tree, 'recovery-' + str(mode)))
            seen.add(key)
        diff = [i for i in sorted(tree) if tree[i] != baseline.get(i)]
        for i in diff[:4]:
            hybrid = baseline.copy()
            hybrid[i] = tree[i]
            key = tuple(sorted(hybrid.items()))
            if key not in seen and check_rooted_repair(net, hybrid, battery):
                out.append((hybrid, 'recovery-local'))
                seen.add(key)
    return out

class PredictiveServiceGainACO:

    def __init__(self, seed, config=None, v84_risk=None, v85_risk=None, v86_risk=None):
        validate_conditional_calibration(v84_risk)
        if not isinstance(v85_risk, dict) or v85_risk.get('version') != 'V85' or (not 0.5 <= v85_risk.get('risk_scale', 0) <= 1):
            raise ValueError('V85 candidate calibration missing')
        if v86_risk is not None and (v86_risk.get('version') != 'V86' or not 0.5 <= v86_risk.get('risk_scale', 0) <= 1):
            raise ValueError('V86 calibration invalid')
        self.seed = int(seed)
        self.config = config or ServiceGainConfig()
        self.v84_risk = v84_risk
        self.v85_risk = v85_risk
        self.risk_scale = 1.0 if v86_risk is None else float(v86_risk['risk_scale'])
        self.pheromone = {}
        self.last_accept = -10000
        self.stats = {'proposals': 0, 'evaluated': 0, 'accepted': 0, 'rejected': 0}

    def choose(self, net, battery, history, baseline, model, calibration, round_idx, observed_faults=frozenset(), service_history=()):
        cfg = self.config
        empty = {'accepted': False, 'changed_nodes': 0, 'alternatives': 0, 'pareto_candidates': 0, 'reason': 'v86_no_accepted_candidate'}
        if not check_rooted_repair(net, baseline, battery):
            return (baseline, {**empty, 'reason': 'invalid_baseline'})
        if round_idx - self.last_accept < cfg.min_gap_rounds:
            return (baseline, {**empty, 'reason': 'v86_cooldown'})
        context, cv, distress = context_of(history, service_history, cfg.context_cv_cutoff)
        caps = self.v84_risk['contexts'][context]
        options = context_candidates(net, battery, baseline, history, service_history, self.seed, round_idx, self.pheromone, cfg)
        options += recovery_candidates(net, battery, baseline, history, self.seed, round_idx, self.pheromone, cfg)
        uniq = {}
        for tree, mode in options:
            if check_rooted_repair(net, tree, battery):
                uniq.setdefault(tuple(sorted(tree.items())), (tree, mode))
        options = list(uniq.values())
        self.stats['proposals'] += len(options)
        if not options:
            return (baseline, {**empty, 'reason': 'v86_no_rooted_route'})
        base_e = load_balance_metrics(net, baseline, battery, history, model, calibration)['total_mj_round']
        candidates = []
        for tree, mode in options:
            changed = sum((tree.get(i) != baseline.get(i) for i in range(1, len(battery))))
            if changed < 1 or changed > cfg.max_changed_parents:
                continue
            e = load_balance_metrics(net, tree, battery, history, model, calibration)['total_mj_round']
            gain = 1.0 - e / max(1e-12, base_e)
            if gain < -cfg.max_energy_increase:
                continue
            candidates.append((gain, changed, tree, mode))
        candidates.sort(key=lambda item: (-item[0], item[1], item[3]))
        candidates = candidates[:cfg.max_evaluated]
        if not candidates:
            return (baseline, {**empty, 'alternatives': len(options), 'reason': 'v86_energy_guard'})
        base_env = envelope(net, baseline, battery, history, cfg.horizon_rounds)
        winners = []
        for gain, changed, tree, mode in candidates:
            self.stats['evaluated'] += 1
            alt_env = envelope(net, tree, battery, history, cfg.horizon_rounds)
            service_gain = alt_env['observed']['service_rounds'] - base_env['observed']['service_rounds']
            worst_loss = max(0.0, max((base_env[s]['service_rounds'] - alt_env[s]['service_rounds'] for s in base_env)))
            min_ratio = min((alt_env[s]['delivered'] / max(1e-09, base_env[s]['delivered']) for s in base_env))
            critical = choose_virtual_relays(net, battery, baseline, tree, cfg.virtual_relays)
            before = virtual_relay_fractions(net, baseline, battery, history, critical)
            after = virtual_relay_fractions(net, tree, battery, history, critical)
            _, v_loss = failure_guard(before, after, float('inf'))
            v_loss = max(0.0, v_loss)
            vcap = min(cfg.max_extra_virtual_loss, caps['virtual_loss_cap'] * self.v85_risk['risk_scale'] * self.risk_scale)
            if distress:
                vcap *= 0.7
            accepted = v_loss <= vcap + 1e-12 and worst_loss <= cfg.max_service_loss_rounds * self.risk_scale + 1e-12 and (min_ratio >= cfg.min_stress_delivery_ratio - 1e-12) and (gain >= cfg.min_energy_saving or service_gain >= cfg.min_service_gain) and (not distress or service_gain >= 0)
            if not accepted:
                continue
            score = 0.03 * (2.0 if distress else 1.0) * service_gain + 2.5 * gain - 0.12 * v_loss - 0.0007 * changed + 0.002 * max(0.0, min_ratio - 1.0)
            winners.append((score, tree, mode, changed, gain, service_gain, worst_loss, min_ratio, v_loss, vcap))
        if not winners:
            self.stats['rejected'] += 1
            return (baseline, {**empty, 'alternatives': len(options), 'pareto_candidates': len(candidates), 'reason': 'v86_service_risk_guard'})
        winners.sort(key=lambda x: (-x[0], x[3], x[2]))
        _, tree, mode, changed, gain, sg, sl, ratio, vl, vcap = winners[0]
        for edge in list(self.pheromone):
            self.pheromone[edge] = max(0.5, self.pheromone[edge] * (1.0 - cfg.pheromone_evaporation))
        for edge in tree.items():
            self.pheromone[edge] = min(3.0, self.pheromone.get(edge, 1.0) + cfg.pheromone_reward)
        self.last_accept = round_idx
        self.stats['accepted'] += 1
        return (tree, {'accepted': True, 'changed_nodes': changed, 'alternatives': len(options), 'pareto_candidates': len(candidates), 'reason': 'v86_predictive_service_accepted', 'candidate_generation_mode': mode, 'observed_context': context, 'predicted_energy_gain': round(gain, 7), 'predicted_service_gain_rounds': round(sg, 7), 'predicted_worst_service_loss_rounds': round(sl, 7), 'predicted_stress_delivery_ratio': round(ratio, 7), 'extra_virtual_relay_loss': round(vl, 7), 'calibrated_virtual_risk_cap': round(vcap, 7)})
