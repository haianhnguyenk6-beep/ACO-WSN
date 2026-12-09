import unittest
from unittest.mock import patch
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
        initial_cost = energy_from_rates(net, tree, rates)
        final_cost = energy_from_rates(net, a, rates)
        pressure = lambda cost: max((cost[i] / b[i] for i in tree if b[i] > 0), default=0.0)
        self.assertLessEqual(pressure(final_cost), pressure(initial_cost) + 1e-10)
        self.assertFalse(any(final_cost[i] > b[i] + 1e-10 and initial_cost[i] <= b[i] + 1e-10 for i in tree))

    def test_synthetic_no_forecast_load_has_no_energy_improving_move(self):
        net = fixed_area_network(61000, 5)
        battery = net.batteries.copy()
        tree = shortest_tree(net, battery, {i: 0.0 for i in range(1, len(battery))})
        refined, moves = refine_tree(net, battery, tree, set(), [[0] * len(battery)] * 8)
        self.assertEqual(refined, tree)
        self.assertEqual(moves, [])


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

    def test_full_exhaustion_service_end_respects_confirmation_window(self):
        pr = dict(hc_lifetime.protocol(), max_rounds=4, reopt_every_rounds=4)
        coords, links = {1: (1.0, 1.0)}, {(1, 0): 1.0}
        args = (91000, 1, 'reactive_aco', 'original_pdr', 'uniform_battery', 0.01)
        with patch.object(hc_lifetime, 'choose_arm', return_value=({1: 0}, {1}, {1})):
            result = hc_lifetime.simulate(*args, pr, coords, links)
            self.assertEqual(result['first_node_dead_round'], 1)
            self.assertEqual(result['joint_service_end_round'], 1)
            self.assertEqual(result['joint_censored'], 0)
            self.assertEqual(result['joint_service_rounds'], 0)
            self.assertAlmostEqual(result['total_sensor_energy_mj_model'], 0.01)
            short = hc_lifetime.simulate(*args, dict(pr, max_rounds=2), coords, links)
            self.assertEqual(short['joint_service_end_round'], 3)
            self.assertEqual(short['joint_censored'], 1)
            exact = hc_lifetime.simulate(*args, dict(pr, max_rounds=3), coords, links)
            self.assertEqual(exact['joint_service_end_round'], 1)
            self.assertEqual(exact['joint_censored'], 0)
