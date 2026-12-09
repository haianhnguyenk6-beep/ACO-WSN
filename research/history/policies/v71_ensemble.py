"""Causal ensemble drift detector (three diverse, correlated indicators).

All indicators are calculated solely from fully observed telemetry prefixes.
Votes are not independent probabilities, and their consensus is NOT a calibrated
false-alarm guarantee. In particular, scenario and true change point are hidden.
"""
from __future__ import annotations
from dataclasses import dataclass
from v70_stream import grouped_load

@dataclass(frozen=True)
class EnsembleConfig:
    window: int = 6
    min_round: int = 10
    consecutive: int = 2
    min_votes: int = 2
    reference_threshold: float = 0.23
    two_window_threshold: float = 0.19
    ewma_threshold: float = 0.19
    ewma_alpha: float = 0.28

class EnsembleDriftMonitor:

    def __init__(self, reference: list[list[int]], config: EnsembleConfig | None=None):
        self.config = config or EnsembleConfig()
        c = self.config
        if len(reference) < c.window or not 0 < c.ewma_alpha < 1 or (not 1 <= c.min_votes <= 3):
            raise ValueError('Invalid ensemble configuration/history')
        self.reference = grouped_load(reference)
        self.ewma = self.reference[:]
        self.processed = 0
        self.streak = 0
        self.alert_round = None
        self.max_votes = 0
        self.max_scores = {'reference': 0.0, 'two_window': 0.0, 'ewma': 0.0}
        self.last_scores = dict(self.max_scores)
        self.last_votes = {'reference': False, 'two_window': False, 'ewma': False}
        self.history = []

    def inspect(self, completed_rows: list[list[int]], current_round: int) -> bool:
        if len(completed_rows) != current_round or current_round < self.processed:
            raise ValueError('Stream prefix length mismatch; future leakage or rewind')
        if current_round != self.processed:
            for row in completed_rows[self.processed:]:
                load = grouped_load([row])
                alpha = self.config.ewma_alpha
                self.ewma = [alpha * x + (1 - alpha) * y for x, y in zip(load, self.ewma)]
            self.processed = current_round
        c = self.config
        if current_round < max(c.min_round, 2 * c.window):
            return False
        recent = grouped_load(completed_rows[-c.window:])
        prior = grouped_load(completed_rows[-2 * c.window:-c.window])
        scores = {'reference': max((abs(a - b) for a, b in zip(recent, self.reference))), 'two_window': max((abs(a - b) for a, b in zip(recent, prior))), 'ewma': max((abs(a - b) for a, b in zip(self.ewma, self.reference)))}
        votes = {'reference': scores['reference'] >= c.reference_threshold, 'two_window': scores['two_window'] >= c.two_window_threshold, 'ewma': scores['ewma'] >= c.ewma_threshold}
        self.last_scores = scores
        self.last_votes = votes
        self.max_scores = {k: max(scores[k], self.max_scores[k]) for k in scores}
        count = sum(votes.values())
        self.max_votes = max(count, self.max_votes)
        if self.alert_round is not None:
            return False
        self.streak = self.streak + 1 if count >= c.min_votes else 0
        self.history.append({'round': current_round + 1, 'votes': count, 'scores': {k: round(v, 5) for k, v in scores.items()}})
        if self.streak >= c.consecutive:
            self.alert_round = current_round
            return True
        return False
