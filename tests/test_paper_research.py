"""Scientific reporting pipeline regression tests; no dependency on NumPy."""
from pathlib import Path
import json, tempfile, unittest
import intel_lab, paper_research

class PaperResearchTests(unittest.TestCase):

    def test_frozen_seed_splits_are_disjoint(self):
        p, h = paper_research.load_protocol()
        self.assertEqual(len(h), 64)
        groups = []
        for v in p['splits'].values():
            groups.append(set(range(v['start'], v['start'] + v['count'])))
        self.assertTrue(all((not groups[i] & groups[j] for i in range(3) for j in range(i + 1, 3))))
        self.assertEqual(p['mote_counts'], [48, 54])
        self.assertEqual(len(p['scenarios']), 3)

    def test_baseline_reproducible_and_unit_bounds(self):
        links = intel_lab.parse_connectivity()
        xy = intel_lab.locations()
        x = paper_research.eval_baseline(70000, 48, 0.12, 4.0, 6, True, xy, links)
        y = paper_research.eval_baseline(70000, 48, 0.12, 4.0, 6, True, xy, links)
        self.assertEqual(x, y)
        self.assertTrue(0 <= x['mean_connected_coverage'] <= x['mean_sensing_coverage'] <= 1)
        self.assertTrue(0 <= x['delivered_packets'] <= x['potential_packets'])

    def test_all_on_senses_more_than_greedy(self):
        xy = intel_lab.locations()
        links = intel_lab.parse_connectivity()
        x = paper_research.eval_baseline(70000, 48, 0.12, 4.0, 4, False, xy, links)
        y = paper_research.eval_baseline(70000, 48, 0.12, 4.0, 4, True, xy, links)
        self.assertGreaterEqual(x['sensing_nodes'], y['sensing_nodes'])
        self.assertGreaterEqual(x['mean_connected_coverage'] + 1e-09, y['mean_connected_coverage'])

    def test_raw_rows_have_accounting_consistency(self):
        p, _ = paper_research.load_protocol()
        rs = paper_research.make_rows({'splits': {'calibration': {'start': 50000, 'count': 1}}, 'scenarios': p['scenarios'][:1], 'mote_counts': [48]}, mode='smoke')
        self.assertEqual(len(rs), 5)
        for r in rs:
            self.assertLessEqual(r['delivered_packets'], r['offered_packets'])
            self.assertEqual(r['potential_packets'], 48 * 24)
            self.assertGreaterEqual(r['energy_mj'], 0)

    def test_bootstrap_pairing(self):
        rows = [{'seed': x, 'algorithm_key': a, 'energy_mj': x if a == 'reactive_aco' else x - 2} for x in range(10) for a in ('reactive_aco', 'efficiency_aco')]
        b = paper_research.bootstrap_paired(rows, 'efficiency_aco', 'reactive_aco', 'energy_mj', n=200)
        self.assertEqual(b['paired_seeds'], 10)
        self.assertEqual(b['ci95'], [-2, -2])
        self.assertEqual(b['mean_diff'], -2)
if __name__ == '__main__':
    unittest.main()
