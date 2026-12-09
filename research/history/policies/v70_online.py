"""Delayed, topology-local online Ridge updates.

Only snapshots whose NEXT FIVE traffic observations have all been seen are
eligible to train. These are *nominal route demand* labels from observed packet
attempts, not measured radio energy and not hidden future observations.
"""
from __future__ import annotations
import copy
from dataclasses import dataclass
from typing import Any
import numpy as np
from v69_data import HORIZON, feature_rows, future_demand
from v69_model import forecast

class OnlineRidge:

    def __init__(self, offline_model: dict, learning_rate: float=0.035):
        self.model = copy.deepcopy(offline_model)
        self.original = np.asarray(self.model['coefficients'], dtype=float)
        self.beta = self.original.copy()
        self.mu = np.asarray(self.model['feature_mean'], dtype=float)
        self.sd = np.asarray(self.model['feature_std'], dtype=float)
        self.lr = learning_rate
        self.updates = 0
        self.examples = 0
        self.matured_starts = []
        self.losses = []
        self.prequential_v69_errors = []
        self.prequential_online_errors = []

    def checkpoint(self):
        result = self.model.copy()
        result['coefficients'] = self.beta.tolist()
        return result

    def update(self, X: list[list[float]], y: list[float], start: int, observed_count: int):
        if start + HORIZON > observed_count:
            raise ValueError('Cannot train on not-yet-observed future traffic')
        if not X:
            return
        mat = np.asarray(X, dtype=float)
        label = np.asarray(y, dtype=float)
        if mat.shape != (len(label), len(self.mu)):
            raise ValueError('Online data dimensions do not match')
        z = np.clip((mat - self.mu) / self.sd, -6.0, 6.0)
        z = np.column_stack((np.ones(len(z)), z))
        for _ in range(2):
            prediction = np.maximum(0.0, z @ self.beta)
            err = np.clip(label - prediction, -1.5, 1.5)
            gradient = z.T @ err / len(z) - 0.018 * (self.beta - self.original)
            self.beta += self.lr * np.clip(gradient, -0.65, 0.65)
            self.beta = np.clip(self.beta, self.original - 1.5, self.original + 1.5)
        self.updates += 1
        self.examples += len(label)
        self.matured_starts.append(start)
        self.losses.append(round(float(np.mean(np.abs(label - prediction))), 6))

@dataclass
class PendingExample:
    start: int
    features: list[list[float]]
    tree: dict[int, int]
    v69_predictions: list[float]
    online_predictions: list[float]

def register_pending(net, tree, history, start: int, offline_model: dict, online_model: OnlineRidge):
    return PendingExample(start=start, features=feature_rows(net, tree, history), tree=tree.copy(), v69_predictions=forecast(offline_model, net, tree, history)[1:], online_predictions=forecast(online_model.checkpoint(), net, tree, history)[1:])

def mature_pending(model: OnlineRidge, net, pending: list[PendingExample], completed: list[list[int]]):
    """Consume eligible windows; leave all incomplete ones queued."""
    outstanding = []
    matured = []
    for example in pending:
        end = example.start + HORIZON
        if end > len(completed):
            outstanding.append(example)
            continue
        labels = future_demand(net, example.tree, completed[example.start:end])[1:]
        model.prequential_v69_errors.extend((abs(y - p) for y, p in zip(labels, example.v69_predictions)))
        model.prequential_online_errors.extend((abs(y - p) for y, p in zip(labels, example.online_predictions)))
        model.update(example.features, labels, example.start, len(completed))
        matured.append(example.start)
    return (outstanding, matured)
