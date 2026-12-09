import unittest
from intel_lab import hill_climb_sources

class HillClimbingTests(unittest.TestCase):

    def test_swap_and_remove_are_feasible_and_deterministic(self):
        parents = {1: 0, 2: 0, 3: 0}
        masks = {1: {0, 1}, 2: {0, 1}, 3: {0, 1}}
        links = {(1, 0): 0.9, (2, 0): 0.99, (3, 0): 0.96}
        a, h = hill_climb_sources({2}, parents, masks, links, 1.0)
        b, k = hill_climb_sources({2}, parents, masks, links, 1.0)
        self.assertEqual((a, h), (b, k))
        self.assertEqual(a, {3})
        self.assertEqual(h['after']['covered_points'], 2)
        self.assertGreaterEqual(h['after']['expected_delivered_per_round'], h['delivery_floor_expected'])
        self.assertLess(h['after']['expected_energy_mj_per_round'], h['before']['expected_energy_mj_per_round'])

    def test_no_move_if_coverage_or_delivery_would_drop(self):
        s, h = hill_climb_sources({1, 2}, {1: 0, 2: 0}, {1: {0}, 2: {1}}, {(1, 0): 0.9, (2, 0): 0.9}, 1.0)
        self.assertEqual(s, {1, 2})
        self.assertEqual(h['moves'], [])

    def test_empty_graph(self):
        s, h = hill_climb_sources(set(), {}, {}, {}, 0.96)
        self.assertEqual(s, set())
        self.assertEqual(h['moves'], [])
