import unittest
from v92_density import fixed_area_network
from v68_core import shortest_tree
from v93_coverage import sensing_masks, coverage_of
from v69_data import observed_rates
from synthetic_hc import greedy_sources

class SyntheticFactorialTests(unittest.TestCase):

    def test_greedy_preserves_original_coverage_and_forecast(self):
        net = fixed_area_network(61000, 7)
        b = net.batteries.copy()
        tree = shortest_tree(net, b, {i: 0.0 for i in range(1, len(b))})
        awake = frozenset(tree)
        masks, area = sensing_masks(net)
        history = [[0] + [1] * 48] * 10
        selected, removed = greedy_sources(net, b, tree, awake, history, masks, 0.01)
        self.assertEqual(coverage_of(masks, awake, area), coverage_of(masks, selected, area))
        rates = observed_rates(history, len(b))
        self.assertGreaterEqual(sum((rates[i] for i in selected)) + 1e-10, 0.95 * sum((rates[i] for i in awake)))
        self.assertEqual(set(removed), set(awake) - set(selected))
        self.assertEqual(greedy_sources(net, b, tree, awake, history, masks, 0.01), (selected, removed))
