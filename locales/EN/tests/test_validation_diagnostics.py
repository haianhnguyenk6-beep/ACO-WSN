"""Read-only validation diagnosis regression tests."""
import json
import threading
import unittest
from urllib.request import Request, urlopen
from pathlib import Path
from app import create_server
from validation_diagnostics import get_diagnostics
ROOT = Path(__file__).resolve().parents[1]

class ValidationDiagnosisTests(unittest.TestCase):

    def test_expected_pass_fail_from_frozen_selection(self):
        data = get_diagnostics()
        expected = {'v105': {'real_joint_route_updates', 'mean_delivered'}, 'v110': {'real_joint_route_updates', 'total_energy'}, 'v113': set()}
        for r in data['records']:
            selection = json.loads((ROOT / ('outputs_' + r['id']) / 'selection.json').read_text())
            failed = {x['id'] for x in r['failed']}
            self.assertEqual(failed, expected[r['id']])
            self.assertEqual(failed, {k for k, v in selection['checks'].items() if not v})
            self.assertEqual(r['passed'], sum(selection['checks'].values()))
            self.assertEqual(r['total'], 15)
        self.assertTrue(data['records'][2]['approved'])

    def test_thresholds_and_evidence_unchanged(self):
        records = get_diagnostics()['records']
        self.assertEqual(records[0]['route_changes'], 0)
        self.assertEqual(records[1]['route_changes'], 0)
        self.assertGreaterEqual(records[2]['route_changes'], 3)
        for r in records:
            self.assertEqual(r['min_route_changes'], 3)
            self.assertEqual(r['topologies'], 24)
            self.assertLessEqual(r['fault_topologies'], 24)
        self.assertLess(records[0]['delivered_candidate'], records[0]['delivered_reference'])
        self.assertGreater(records[1]['energy_candidate'], records[1]['energy_reference'])
        self.assertIn('không áp dụng', get_diagnostics()['intel_lab']['note'])

    def test_diagnostic_page_and_api(self):
        server = create_server(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = 'http://127.0.0.1:' + str(server.server_port)
        try:
            with urlopen(url + '/kiem-chung-thuat-toan', timeout=10) as r:
                s = r.read().decode('utf8')
                self.assertIn('Why did a strategy fail validation?', s)
                self.assertIn('/assets/research_diagnostics.js', s)
                self.assertIn('Validation Analysis', s)
            with urlopen(url + '/api/research/diagnostics', timeout=10) as r:
                payload = json.loads(r.read())
                self.assertEqual(len(payload['records']), 3)
            for path in ('/assets/research_diagnostics.js', '/assets/research_diagnostics.css', '/FINAL_SUBMISSION/GIAI_THICH_KIEM_CHUNG.md'):
                with urlopen(url + path, timeout=10) as r:
                    self.assertEqual(r.status, 200)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_vietnamese_reading_view_and_original_markdown(self):
        server = create_server(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f'http://127.0.0.1:{server.server_port}'
        guide = '/FINAL_SUBMISSION/GIAI_THICH_KIEM_CHUNG'
        try:
            with urlopen(base + '/kiem-chung-thuat-toan', timeout=5) as response:
                self.assertIn(guide + '.html', response.read().decode('utf-8'))
            browser = Request(base + guide + '.md', headers={'Accept': 'text/html,application/xhtml+xml'})
            with urlopen(browser, timeout=5) as response:
                self.assertTrue(response.geturl().endswith(guide + '.html'))
                self.assertEqual(response.headers.get_content_type(), 'text/html')
                self.assertEqual(response.headers.get_content_charset(), 'utf-8')
                page = response.read().decode('utf-8')
                for item in ('<h1', 'Vì sao thuật toán', '<table>', '<ul>', '<code>', '135,1667', 'Causal Efficiency ACO', 'Bằng chứng và tệp đối chiếu', 'GIAI_THICH_KIEM_CHUNG.md?raw=1'):
                    self.assertIn(item, page)
            original = (ROOT / (guide[1:] + '.md')).read_bytes()
            for url, accept in ((guide + '.md', '*/*'), (guide + '.md?raw=1', 'text/html')):
                with urlopen(Request(base + url, headers={'Accept': accept}), timeout=5) as response:
                    self.assertEqual(response.headers.get_content_charset(), 'utf-8')
                    self.assertEqual(response.read(), original)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
if __name__ == '__main__':
    unittest.main()
