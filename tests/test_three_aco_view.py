"""Regression tests: course-project presentation shows only the 3 ACO variants.

Historical five-method results and endpoints remain available for archival verification.
"""
import csv
import hashlib
import json
import threading
import unittest
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError
from research_extension import ACO_KEYS, three_comparison, live_three
from app import create_server
ROOT = Path(__file__).resolve().parents[1]

class ThreeACOTests(unittest.TestCase):

    def test_frozen_three_aco_subset_by_split(self):
        for split, count in (('calibration', 16), ('validation', 32), ('holdout', 48)):
            data = three_comparison(split=split, scenario='base', motes=48)
            self.assertEqual(data['seed_count'], count)
            self.assertEqual(tuple((a['key'] for a in data['algorithms'])), ACO_KEYS)
            self.assertTrue(all((len(a['series']) == count for a in data['algorithms'])))
        self.assertRaises(ValueError, three_comparison, 'invalid', 'base', 48)

    def test_live_only_runs_three_aco_and_is_repeatable(self):
        actual = live_three(seed=44053, count=48, min_pdr=0.12, radius=4.0, rounds=24)
        self.assertEqual(tuple((a['key'] for a in actual['algorithms'])), ACO_KEYS)
        self.assertEqual(actual, live_three(seed=44053, count=48, min_pdr=0.12, radius=4.0, rounds=24))
        self.assertTrue(all((0 <= a['connected_coverage'] <= 1 for a in actual['algorithms'])))
        self.assertRaises(ValueError, live_three, 44053, 48, 0.12, 4.0, 25)

    def test_project_pages_no_non_aco_display_and_csv_filtered(self):
        for p in (ROOT / 'templates').glob('*.html'):
            content = p.read_text(encoding='utf-8')
            self.assertNotIn('Phân tích 5 thuật toán', content, p.name)
            self.assertNotIn('Dijkstra All-On', content, p.name)
            self.assertNotIn('Greedy Coverage + Dijkstra', content, p.name)
        aco_csv = ROOT / 'NCKH_REPORT' / 'RAW_3_ACO.csv'
        with aco_csv.open(encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 1728)
        self.assertEqual(set((r['algorithm_key'] for r in rows)), set(ACO_KEYS))
        with (ROOT / 'NCKH_REPORT' / 'RAW_RESULTS.csv').open(encoding='utf-8-sig', newline='') as f:
            self.assertEqual(sum((1 for _ in csv.DictReader(f))), 2880)

    def test_new_http_and_new_figures(self):
        server = create_server(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = 'http://127.0.0.1:' + str(server.server_port)
        try:
            for uri in ('/phan-tich', '/bao-cao', '/NCKH_REPORT/BAO_CAO_3_ACO.html'):
                with urlopen(base + uri, timeout=20) as r:
                    self.assertEqual(r.status, 200)
                    page = r.read().decode('utf8')
                    self.assertNotIn('Dijkstra All-On', page)
            for uri in ('/api/research/three?split=holdout&scenario=base&motes=48', '/api/research/live_three?seed=44053&count=48&pdr=.12&radius=4'):
                with urlopen(base + uri, timeout=35) as r:
                    data = json.loads(r.read())
                    self.assertEqual([a['key'] for a in data['algorithms']], list(ACO_KEYS))
            for name in ('BAO_CAO_3_ACO.pdf', 'BAO_CAO_3_ACO.docx', 'SLIDE_3_ACO.pptx', 'LIFETIME_RAW_3_ACO.csv', 'LIFETIME_SUMMARY_3_ACO.csv'):
                with urlopen(base + '/NCKH_REPORT/' + name, timeout=10) as r:
                    self.assertEqual(r.status, 200)
                    self.assertTrue(r.read())
            for uri in ('/api/research/five', '/api/research/live_five', '/NCKH_REPORT/RAW_RESULTS.csv', '/FINAL_SUBMISSION/BAO_CAO_KHOA_HOC_NCKH_CUOI_CUNG.pdf'):
                with self.assertRaises(HTTPError) as ctx:
                    urlopen(base + uri, timeout=10)
                self.assertEqual(ctx.exception.code, 404)
            with urlopen(base + '/api/research/design', timeout=10) as r:
                design = json.loads(r.read())
                self.assertEqual(set(design['algorithm_names']), set(ACO_KEYS))
                self.assertEqual(design['total_rows'], 1728)
            for file in ('ACO3_ENERGY_DELIVERY.png', 'ACO3_LIFETIME.png', 'ACO3_COVERAGE_THEO_SEED.png', 'ACO3_ENERGY_COVERAGE.png'):
                with urlopen(base + '/NCKH_REPORT/FIGURES/' + file, timeout=15) as r:
                    self.assertEqual(r.status, 200)
                    self.assertEqual(r.headers.get_content_type(), 'image/png')
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
if __name__ == '__main__':
    unittest.main()
