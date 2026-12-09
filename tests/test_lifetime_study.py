"""Regression checks for exploratory counterfactual energy / lifetime simulator."""
import unittest
import intel_lab, lifetime_study

class LifetimeStudyTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.pr = lifetime_study.protocol()
        cls.coords = intel_lab.locations()
        cls.links = intel_lab.parse_connectivity()

    def test_disjoint_frozen_seed_splits(self):
        ss = self.pr['seed_splits']
        a = set(range(ss['development']['start'], ss['development']['start'] + ss['development']['count']))
        b = set(range(ss['holdout']['start'], ss['holdout']['start'] + ss['holdout']['count']))
        self.assertFalse(a.intersection(b))

    def test_measured_dataset_and_model_identification(self):
        self.assertEqual(len(self.coords), 54)
        self.assertEqual(len(self.links), 2916)
        self.assertNotIn((1, 1), self.links)

    def test_battery_heterogeneity_is_paired_and_bounded(self):
        a = lifetime_study.battery_budgets(range(1, 55), 90000, 6.0, 'heterogeneous_battery')
        b = lifetime_study.battery_budgets(range(1, 55), 90000, 6.0, 'heterogeneous_battery')
        self.assertEqual(a, b)
        self.assertTrue(all((4.2 <= v <= 7.8 for v in a.values())))

    def test_stressed_pdr_is_never_better_and_reproducible(self):
        s = lifetime_study.link_scenario(self.links, 90000, 'link_degradation')
        self.assertEqual(s, lifetime_study.link_scenario(self.links, 90000, 'link_degradation'))
        self.assertTrue(all((s[k] <= v for k, v in self.links.items())))
        self.assertTrue(any((s[k] < v for k, v in self.links.items())))

    def test_model_lifetime_is_deterministic_and_censored_honestly(self):
        pr = dict(self.pr, max_rounds=12, reopt_every_rounds=6)
        kw = (90000, 48, 'greedy_dijkstra', 'original_pdr', 'uniform_battery', 6.0, pr, self.coords, self.links)
        a = lifetime_study.simulate(*kw)
        b = lifetime_study.simulate(*kw)
        self.assertEqual(a, b)
        self.assertTrue(0 <= a['joint_service_rounds'] <= 12)
        self.assertTrue(a['total_sensor_energy_mj_model'] <= a['battery_total_initial_mj'] + 0.0001)
        self.assertTrue(0 <= a['average_connected_coverage'] <= 1)
        self.assertTrue(0 <= a['average_delivery_per_potential'] <= 1)
        self.assertEqual(a['fnd_censored'], int(a['first_node_dead_round'] == 13))

    def test_all_five_algorithms_produce_finite_results(self):
        pr = dict(self.pr, max_rounds=8, reopt_every_rounds=8)
        for arm in lifetime_study.ARMS:
            with self.subTest(arm=arm):
                r = lifetime_study.simulate(90001, 48, arm, 'original_pdr', 'uniform_battery', 6.0, pr, self.coords, self.links)
                self.assertGreaterEqual(r['delivered_packets'], 0)
                self.assertGreaterEqual(r['total_sensor_energy_mj_model'], 0)
                self.assertTrue(0 <= r['alive_end'] <= 48)
if __name__ == '__main__':
    unittest.main()
