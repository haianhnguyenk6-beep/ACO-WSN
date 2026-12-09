import unittest
from intel_lab import trial, factorial, ALGORITHMS

class FactorialACOTest(unittest.TestCase):

    def test_factorial_independent_switches_and_constraints(self):
        base = trial(seed=44053, greedy=False)
        for greedy, hc in ((False, True), (True, False), (True, True)):
            result = trial(seed=44053, greedy=greedy, hill_climbing=hc)
            self.assertEqual(result['greedy'], greedy)
            for key in ALGORITHMS:
                a = result['algorithms'][key]
                self.assertEqual(a['parent_routes'], base['algorithms'][key]['parent_routes'])
                self.assertEqual(a['greedy_applied'], greedy)
                self.assertEqual(a['hill_climbing']['applied'], hc)
                if hc:
                    h = a['hill_climbing']
                    self.assertGreaterEqual(h['after']['covered_points'], h['before']['covered_points'])
                    self.assertGreaterEqual(h['after']['expected_delivered_per_round'] + 1e-09, h['delivery_floor_expected'])
                    self.assertLessEqual(h['after']['expected_energy_mj_per_round'], h['before']['expected_energy_mj_per_round'] + 1e-09)
                else:
                    self.assertEqual(a['hill_climbing']['moves'], [])
        legacy = trial(seed=44053)
        self.assertEqual(legacy['algorithms']['reactive_aco']['summary'], base['algorithms']['reactive_aco']['summary'])
        self.assertEqual(legacy['algorithms']['reserve_joint_aco']['summary'], trial(seed=44053, greedy=True)['algorithms']['reserve_joint_aco']['summary'])

    def test_twelve_configurations(self):
        data = factorial(seeds=1, rounds=4)
        self.assertEqual(len(data['rows']), 12)
        self.assertEqual(len({(x['key'], x['mode']) for x in data['rows']}), 12)
