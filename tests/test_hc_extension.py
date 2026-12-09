import unittest
from v92_density import fixed_area_network
from v68_core import shortest_tree
from v73_faults import check_rooted_repair
from synthetic_hc import refine_tree
from v69_data import observed_rates, energy_from_rates
import intel_lab, hc_lifetime

class HCExtensionTests(unittest.TestCase):

    def test_synthetic_preserves_tree_and_energy(self):
        net = fixed_area_network(61000, 7)
        b = net.batteries.copy()
        tree = shortest_tree(net, b, {i: 0.04 * (i % 3) for i in range(1, len(b))})
        awake = set(tree)
        hist = [[0] + [1] * 48 for _ in range(8)]
        a, m = refine_tree(net, b, tree, awake, hist)
        c, n = refine_tree(net, b, tree, awake, hist)
        self.assertEqual((a, m), (c, n))
        self.assertEqual(set(a), set(tree))
        self.assertTrue(check_rooted_repair(net, a, b))
        self.assertLessEqual(len(m), 20)
        rates = observed_rates(hist, len(b))
        self.assertLessEqual(sum(energy_from_rates(net, a, rates)), sum(energy_from_rates(net, tree, rates)) + 1e-09)
        self.assertTrue(all((x['predicted_energy_after'] < x['predicted_energy_before'] for x in m)))

    def test_lifetime_reactive_unchanged(self):
        p = dict(hc_lifetime.protocol(), max_rounds=8, reopt_every_rounds=4)
        args = (91000, 48, 'reactive_aco', 'original_pdr', 'uniform_battery', 12.0, p, intel_lab.locations(), intel_lab.parse_connectivity())
        self.assertEqual(hc_lifetime.simulate(*args, False), hc_lifetime.simulate(*args, True))

    def test_lifetime_energy_budget(self):
        p = dict(hc_lifetime.protocol(), max_rounds=8, reopt_every_rounds=4)
        r = hc_lifetime.simulate(91000, 48, 'reserve_joint_aco', 'original_pdr', 'uniform_battery', 12.0, p, intel_lab.locations(), intel_lab.parse_connectivity(), True)
        self.assertGreaterEqual(r['average_connected_coverage'], 0)
        self.assertLessEqual(r['average_connected_coverage'], 1)
        self.assertLessEqual(r['total_sensor_energy_mj_model'], 576)
