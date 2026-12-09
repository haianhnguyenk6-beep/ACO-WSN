"""Exogenous attempt traces with a seeded, non-stationary workload.

The complete trace is a SIMULATOR-ONLY object. Routing, drift monitoring and
online adaptation get a strictly chronological prefix of already observed
attempts. Scenario names configure the simulator; they are not input to policy.
"""
from __future__ import annotations
import random
from dataclasses import dataclass
from v69_data import HISTORY
STREAM_SCENARIOS = ('stationary', 'surge', 'collapse', 'hotspot_shift')

def make_trace(seed: int, n_nodes: int, scenario: str, rounds: int=44, shift_round: int=21):
    if scenario not in STREAM_SCENARIOS:
        raise ValueError('Unknown streaming scenario')
    if n_nodes < 2 or rounds <= 0 or (not 0 < shift_round < rounds):
        raise ValueError('Invalid network or stream length')
    rng = random.Random(seed * 1000709 + 70013 + STREAM_SCENARIOS.index(scenario) * 347)
    rates = [0.0] + [max(0.05, min(0.95, [0.78, 0.6, 0.42][i % 3] + rng.uniform(-0.06, 0.06))) for i in range(1, n_nodes)]
    post = rates[:]
    for i in range(1, n_nodes):
        if scenario == 'surge':
            post[i] = min(0.97, rates[i] + (0.4 if i % 3 == 2 else 0.16))
        elif scenario == 'collapse':
            post[i] = max(0.04, rates[i] - (0.47 if i % 3 == 1 else 0.2))
        elif scenario == 'hotspot_shift':
            post[i] = {0: 0.15, 1: 0.25, 2: 0.95}[i % 3]
    trace = []
    for idx in range(HISTORY + rounds):
        current = rates if idx < HISTORY + shift_round else post
        trace.append([0] + [int(rng.random() < current[i]) for i in range(1, n_nodes)])
    return trace

def grouped_load(rows: list[list[int]]) -> list[float]:
    """Only completed telemetry rows. Return global and three sector means."""
    if not rows:
        raise ValueError('Need observed rows')
    n = len(rows[0])
    output = []
    for group in (None, 0, 1, 2):
        ids = [i for i in range(1, n) if group is None or i % 3 == group]
        if not ids:
            output.append(0.0)
            continue
        output.append(sum((row[i] for row in rows for i in ids)) / (len(ids) * len(rows)))
    return output

@dataclass
class DriftMonitor:
    reference: list[list[int]]
    threshold: float = 0.23
    window: int = 6
    min_round: int = 8
    consecutive: int = 2

    def __post_init__(self):
        if len(self.reference) < self.window:
            raise ValueError('Too little reference history')
        if not 0 < self.threshold < 1:
            raise ValueError('Bad drift threshold')
        self.reference_load = grouped_load(self.reference)
        self.alert_round = None
        self.streak = 0
        self.max_score = 0.0
        self.last_score = 0.0

    def inspect(self, completed_rows: list[list[int]], current_round: int):
        """Call BEFORE round current_round; inputs contain no current/future row.

        current_round is 0-based, and completed_rows contains exactly that
        many observed simulation rounds. No alert on the warmup-only period.
        """
        if len(completed_rows) != current_round:
            raise ValueError('Stream prefix length mismatch (future leakage risk)')
        if len(completed_rows) < max(self.min_round, self.window):
            return False
        current = grouped_load(completed_rows[-self.window:])
        self.last_score = max((abs(a - b) for a, b in zip(current, self.reference_load)))
        self.max_score = max(self.max_score, self.last_score)
        if self.alert_round is not None:
            return False
        self.streak = self.streak + 1 if self.last_score >= self.threshold else 0
        if self.streak >= self.consecutive:
            self.alert_round = current_round
            return True
        return False
