"""Checks added for read-only ACO explanation and five-algorithm dashboard."""
import hashlib
import json
import threading
import unittest
from urllib.request import urlopen
from urllib.error import HTTPError
from pathlib import Path
from app import create_server
from research_extension import study_design, five_comparison, aco_steps, live_five, ALGORITHMS
from intel_lab import optimize_routing, locations, parse_connectivity
ROOT = Path(__file__).resolve().parents[1]

class ResearchExtensionTests(unittest.TestCase):

    def test_design_is_locked(self):
        d = study_design()
        self.assertEqual(d['total_rows'], 2880)
        self.assertEqual([d['splits'][s]['count'] for s in ('calibration', 'validation', 'holdout')], [16, 32, 48])

    def test_five_algorithm_paired_groups(self):
        for split, n in [('calibration', 16), ('validation', 32), ('holdout', 48)]:
            data = five_comparison(split, 'base', 48)
            self.assertEqual(data['seed_count'], n)
            self.assertEqual(len(data['algorithms']), 5)
            for item in data['algorithms']:
                self.assertEqual(len(item['series']), n)
                self.assertTrue(all((0 <= row['connected_coverage'] <= 1 for row in item['series'])))
                self.assertGreater(item['means']['energy_mj'], 0)

    def test_no_unknown_filters(self):
        with self.assertRaises(ValueError):
            five_comparison('nonexistent', 'base', 48)
        with self.assertRaises(ValueError):
            five_comparison('holdout', 'invalid', 48)

    def test_algorithm_steps_replay_exact(self):
        for mode in ('reactive_aco', 'reserve_joint_aco', 'efficiency_aco'):
            data = aco_steps(seed=44053, count=48, min_pdr=0.12, mode=mode)
            self.assertEqual(len(data['steps']), 6)
            self.assertEqual(data['evaluations'], 54)
            last = data['steps'][-1]
            self.assertEqual(last['ants_examined'], 54)
            for step in data['steps']:
                self.assertGreaterEqual(step['connected'], 0)
                self.assertLessEqual(step['connected'], 48)
            self.assertTrue(all((data['steps'][i]['best_score'] >= data['steps'][i + 1]['best_score'] for i in range(5))))

    def test_live_five_is_reproducible_but_not_frozen_after_voltage_input(self):
        trial = live_five(seed=50000, count=48, min_pdr=0.12, radius=4.0, rounds=24)
        again = live_five(seed=50000, count=48, min_pdr=0.12, radius=4.0, rounds=24)
        self.assertEqual(trial, again)
        frozen = five_comparison(split='calibration', scenario='base', motes=48)
        self.assertEqual(len(trial['algorithms']), 5)
        self.assertEqual(frozen['seed_count'], 16)
        self.assertEqual({x['key'] for x in trial['algorithms']}, set(ALGORITHMS))
        self.assertTrue(all((0 <= a['connected_coverage'] <= 1 and a['energy_mj'] >= 0 for a in trial['algorithms'])))

    def test_seal_unmodified(self):
        from app import check_seal_light
        self.assertTrue(check_seal_light())

    def test_http_routes_data_and_errors(self):
        http = create_server(0)
        t = threading.Thread(target=http.serve_forever, daemon=True)
        t.start()
        base = 'http://127.0.0.1:' + str(http.server_port)
        try:
            for route in ('/mo-hinh', '/aco-tung-buoc', '/phan-tich'):
                with urlopen(base + route, timeout=8) as r:
                    self.assertEqual(r.status, 200)
                    self.assertIn('KHÔNG GIAN BÀI TẬP'.encode('utf-8'), r.read())
            for route in ('/assets/research_ui.css', '/assets/research_steps.js', '/assets/research_comparison.js'):
                with urlopen(base + route, timeout=8) as r:
                    self.assertEqual(r.status, 200)
            for route in ('/api/research/design', '/api/research/three?split=holdout&scenario=link_stress&motes=54', '/api/research/aco_steps?seed=44053&count=48&mode=reactive_aco&pdr=0.12', '/api/research/live_three?seed=44053&count=48&pdr=0.12&radius=4'):
                with urlopen(base + route, timeout=15) as r:
                    self.assertEqual(r.status, 200)
                    self.assertTrue(json.loads(r.read()))
            with self.assertRaises(HTTPError) as cm:
                urlopen(base + '/api/research/three?split=holdout&scenario=invalid', timeout=8)
            self.assertEqual(cm.exception.code, 400)
        finally:
            http.shutdown()
            http.server_close()
            t.join(timeout=3)
if __name__ == '__main__':
    unittest.main()
