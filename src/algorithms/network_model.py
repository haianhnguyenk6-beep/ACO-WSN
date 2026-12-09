"""Ridge demand forecaster plus topology-cluster conformal upper calibration.

Conformal split unit: physical network topology; all node errors for a
calibration topology are aggregated by max, never treated as i.i.d. sensors.
"""
from __future__ import annotations
import math
from statistics import mean
import numpy as np
from v68_core import make_network, shortest_tree, candidate_tree
from v69_data import HISTORY, HORIZON, SCENARIOS, feature_rows, future_demand, traffic_trace
SCHEMA = 'v69_ridge_energy_forecast_v1'

def samples_for_seed(seed: int, scenario: str, positions=(0, 10, 20)):
    net = make_network(seed)
    trace = traffic_trace(seed, len(net.batteries), scenario, rounds=HISTORY + max(positions) + HORIZON)
    samples = []
    for pos in positions:
        history = trace[pos:pos + HISTORY]
        future = trace[pos + HISTORY:pos + HISTORY + HORIZON]
        base = shortest_tree(net, net.batteries)
        tree = base if pos != 10 else candidate_tree(net, net.batteries, base, alpha=0.22)
        X = feature_rows(net, tree, history)
        y = future_demand(net, tree, future)[1:]
        samples.append((X, y))
    return samples

def fit_model(seeds: list[int], ridge_penalty: float=3.0):
    X, y = ([], [])
    for seed in seeds:
        scenario = SCENARIOS[seed % len(SCENARIOS)]
        for rows, target in samples_for_seed(seed, scenario):
            X.extend(rows)
            y.extend(target)
    mat = np.asarray(X, dtype=float)
    target = np.asarray(y, dtype=float)
    mu = mat.mean(axis=0)
    sd = mat.std(axis=0)
    sd[sd < 1e-09] = 1.0
    normalized = (mat - mu) / sd
    augmented = np.column_stack((np.ones(len(mat)), normalized))
    reg = np.eye(augmented.shape[1]) * float(ridge_penalty)
    reg[0, 0] = 0.0
    beta = np.linalg.solve(augmented.T @ augmented + reg, augmented.T @ target)
    predictions = np.maximum(0.0, augmented @ beta)
    mae = float(np.mean(np.abs(predictions - target)))
    return {'schema': SCHEMA, 'horizon': HORIZON, 'history': HISTORY, 'features': mat.shape[1], 'train_topologies': len(seeds), 'train_rows': len(y), 'ridge_penalty': ridge_penalty, 'feature_mean': mu.tolist(), 'feature_std': sd.tolist(), 'coefficients': beta.tolist(), 'train_mae_mj': round(mae, 6), 'warning': 'Synthetic workload; model forecast is NOT real-world battery failure probability.'}

def forecast(model: dict, net, tree: dict, history: list[list[int]]):
    if model.get('schema') != SCHEMA or model.get('horizon') != HORIZON:
        raise ValueError('Wrong checkpoint schema or horizon')
    X = np.asarray(feature_rows(net, tree, history, HORIZON), dtype=float)
    mu = np.asarray(model['feature_mean'], dtype=float)
    sd = np.asarray(model['feature_std'], dtype=float)
    beta = np.asarray(model['coefficients'], dtype=float)
    if X.shape[1] != len(mu) or len(beta) != len(mu) + 1:
        raise ValueError('Invalid checkpoint dimensions')
    predictions = beta[0] + (X - mu) / sd @ beta[1:]
    return [0.0] + [max(0.0, float(p)) if i in tree else 0.0 for i, p in enumerate(predictions, 1)]

def cluster_scores(model: dict, seeds: list[int]):
    scores = []
    absolute_errors = []
    for seed in seeds:
        net = make_network(seed)
        scenario = SCENARIOS[seed % len(SCENARIOS)]
        worst = -float('inf')
        for X, labels in samples_for_seed(seed, scenario):
            trace = None
            mat = np.asarray(X)
            mu = np.asarray(model['feature_mean'])
            sd = np.asarray(model['feature_std'])
            beta = np.asarray(model['coefficients'])
            pred = np.maximum(0.0, beta[0] + (mat - mu) / sd @ beta[1:])
            for true, p in zip(labels, pred):
                worst = max(worst, (float(true) - float(p)) / max(0.05, float(p)))
                absolute_errors.append(abs(float(true) - float(p)))
        scores.append(float(worst))
    return (scores, absolute_errors)

def conformal_upper(scores: list[float], alpha: float=0.15):
    if not 0 < alpha < 1:
        raise ValueError('alpha must be in (0,1)')
    n = len(scores)
    if n == 0:
        raise ValueError('No calibration topologies')
    rank = math.ceil((n + 1) * (1 - alpha))
    if rank > n:
        return float('inf')
    return max(0.0, float(sorted(scores)[rank - 1]))

def calibrate(model: dict, calibration_seeds: list[int], alpha: float=0.15):
    scores, abs_err = cluster_scores(model, calibration_seeds)
    q = conformal_upper(scores, alpha)
    if not math.isfinite(q):
        raise ValueError('Not enough topologies for requested alpha')
    return {'schema': 'v69_cluster_max_upper_v1', 'alpha': alpha, 'topologies': len(calibration_seeds), 'max_over': 'all nodes and 3 fixed snapshots within each topology', 'normalized_upper_residual_q': round(q, 10), 'calibration_mae_mj': round(mean(abs_err), 6), 'calibration_max_scores': [round(s, 6) for s in scores], 'interpretation': 'Marginal upper coverage for a new exchangeable synthetic topology under the fixed-snapshot protocol only; NOT conditional/dynamic guarantee.'}

def upper_demand(prediction: list[float], calibration: dict):
    q = float(calibration['normalized_upper_residual_q'])
    return [0.0] + [max(0.0, x + q * max(0.05, x)) for x in prediction[1:]]
