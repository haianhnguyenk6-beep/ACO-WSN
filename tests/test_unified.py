"""Compact package regression tests (stdlib web + optional NumPy simulation)."""
import json, threading, urllib.request, urllib.error
from pathlib import Path
import unittest
from importlib.util import find_spec
ROOT = Path(__file__).resolve().parents[1]

class UnifiedTests(unittest.TestCase):

    def test_saved_gate_and_light_seal(self):
        from app import check_seal_light
        p = check_seal_light()
        sel = json.loads((ROOT / 'outputs_v113/selection.json').read_text('utf8'))
        assert sel['approved'] is True
        assert len(sel['checks']) == sum(sel['checks'].values()) == 15
        assert len(p['validation_cases']) == 24
        assert len(p['holdout_cases']) == 36

    @unittest.skipUnless(find_spec('numpy') is not None, 'NumPy is required for this simulation')
    def test_full_chain_seal(self):
        from v113_study import verify_validation, OUT
        verify_validation(OUT)

    def test_http_dashboard_csv_and_charts(self):
        from app import create_server
        http = create_server(0)
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        url = f'http://127.0.0.1:{http.server_port}'
        try:

            def load(route):
                with urllib.request.urlopen(url + route, timeout=5) as r:
                    return (r.status, r.read(), r.headers)
            assert load('/')[0] == 200
            homepage = load('/')[1]
            assert b'/intel-lab' in homepage and b'/bao-cao' in homepage
            assert b'benchmark-section' in homepage and b'simulator-section' in homepage
            data = json.loads(load('/api/v113/results')[1])
            assert data['selection']['approved']
            assert sum(data['selection']['checks'].values()) == 15
            assert load('/api/v113/chart/v113_validation_comparison.png')[0] == 200
            js = load('/assets/benchmark_ui.js')[1]
            assert b'benchmark-source' in js and b'trial-chart' in js and (b'csv-export' in js)
            assert b'runTrial' in js and b'data-algorithm' in js and (b'data-tick-round' in js)
            assert load('/api/v113/download/validation_pairs.csv')[0] == 200
            try:
                load('/api/v113/download/../../protocol.json')
                assert False, 'path traversal accepted'
            except urllib.error.HTTPError as e:
                assert e.code == 404
        finally:
            http.shutdown()
            http.server_close()

    @unittest.skipUnless(find_spec('numpy') is not None, 'NumPy is required for this simulation')
    def test_pair_simulation(self):
        from app import simulate_once
        x = simulate_once({'seed': ['44053'], 'side': ['4'], 'traffic': ['stationary'], 'fault': ['single_relay'], 'regime': ['aggregate_matched']})
        assert x['paired'] is True
        assert set(x['runs']) == {'v69', 'v105', 'v113'}
        assert all((len(x['runs'][p]['trace']) == 44 for p in ('v69', 'v105', 'v113')))
        for i in range(44):
            rows = [x['runs'][p]['trace'][i] for p in ('v69', 'v105', 'v113')]
            assert len({r['round'] for r in rows}) == 1
            assert len({r['attempted'] for r in rows}) == 1
            assert all(('energy_mj' in r and 'connected_coverage' in r for r in rows))

    def test_seed_coverage_comes_from_sealed_rows(self):
        from app import frozen_coverage_by_seed, read, OUT
        for split, n in [('validation', 24), ('holdout', 36)]:
            results = frozen_coverage_by_seed({'set': [split]})
            raw = read(OUT / f'{split}.json')['rows']
            assert len(results['rows']) == n == len(raw)
            for row, a in zip(raw, results['rows']):
                assert int(row['seed']) == a['seed']
                assert a['sensing']['v113'] == float(row['v110_mean_post_sensing_coverage'])
                assert a['connected']['v113'] == float(row['v110_mean_post_connected_coverage'])
                for key in ('sensing', 'connected'):
                    assert all((0 <= a[key][arm] <= 1 for arm in ('v69', 'v105', 'v113')))

    @unittest.skipUnless(find_spec('numpy') is not None, 'NumPy is required for this simulation')
    def test_7_by_7_three_paired_algorithms(self):
        from app import simulate_once
        data = simulate_once({'seed': ['44053'], 'side': ['7'], 'regime': ['aggregate_matched'], 'traffic': ['stationary'], 'fault': ['single_relay']})
        assert data['paired'] and len(data['geometry']['nodes']) == 49
        assert set(data['runs']) == {'v69', 'v105', 'v113'}
        assert all((len(run['trace']) == 44 for run in data['runs'].values()))
        assert len(set((tuple((row['attempted'] for row in run['trace'])) for run in data['runs'].values()))) == 1
        assert len(set((tuple(((x['round'], tuple(x['failed_nodes'])) for x in run['fault_events'])) for run in data['runs'].values()))) == 1
        assert all((0 <= run['mean_post_sensing_coverage'] <= 1 for run in data['runs'].values()))

    def test_seed_coverage_http_endpoint(self):
        import threading, urllib.request
        from app import create_server
        http = create_server(0)
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            url = f'http://127.0.0.1:{http.server_port}'
            data = json.load(urllib.request.urlopen(url + '/api/v113/coverage_seeds?set=holdout', timeout=5))
            assert len(data['rows']) == 36
            with urllib.request.urlopen(url + '/assets/benchmark_ui.js', timeout=5) as response:
                script = response.read().decode('utf8')
            assert 'runMulti' in script and 'coveragePlot' in script and ('exportLiveSeedCSV' in script)
        finally:
            http.shutdown()
            http.server_close()
