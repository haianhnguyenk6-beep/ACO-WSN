"""Tests use GENERATED PDR fixtures, never presented as Intel measurements."""
import gzip, json, math, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import intel_lab

class IntelLabTests(unittest.TestCase):

    def test_official_coordinates_complete(self):
        coords = intel_lab.locations()
        self.assertEqual(len(coords), 54)
        self.assertEqual(coords[1], (21.5, 23.0))
        self.assertEqual(coords[54], (26.5, 2.0))

    def test_offline_dataset_bundled_and_ready(self):
        status = intel_lab.read_status()
        self.assertTrue(status['connectivity_ready'])
        self.assertEqual(status['coordinates'], 54)
        self.assertEqual(status['connectivity_records'], 2916)
        self.assertEqual(status['connectivity_mode'], 'bundled_quantized_measured_pdr')
        links = intel_lab.parse_connectivity()
        self.assertAlmostEqual(links[1, 0], 0.7538176770013882, delta=8e-06)
        self.assertAlmostEqual(links[54, 53], 0.7406852649316608, delta=8e-06)
        self.assertNotIn((1, 1), links)

    def test_original_source_special_header_and_self_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'connectivity.txt'
            path.write_text('1 0 0.5\n1 1 0\n0 31 \n1 31 0.3\n', encoding='utf8')
            p = intel_lab.parse_connectivity(path, require_full=False)
            self.assertEqual(len(p), 2)
            self.assertEqual(p[1, 31], 0.3)
            self.assertNotIn((1, 1), p)

    def test_directed_pdr_is_not_symmetrized(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'connections.txt'
            path.write_text('1 0 0.6\n1 2 0.1\n2 1 0.9\n', encoding='utf8')
            x = intel_lab.parse_connectivity(path, require_full=False)
            self.assertNotEqual(x[1, 2], x[2, 1])
            self.assertEqual(x[1, 0], 0.6)
            self.assertNotIn((0, 1), x)

    def test_incomplete_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'connectivity.txt'
            p.write_text('1 0 .1\n', encoding='utf8')
            with self.assertRaises(ValueError):
                intel_lab.parse_connectivity(p)

    def test_almost_complete_pdr_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = intel_lab.DATA / 'connectivity.txt'
            rows = source.read_text(encoding='utf8').splitlines()
            reduced = [row for row in rows if not row.startswith('1 2 ')]
            self.assertEqual(len(rows) - len(reduced), 1)
            path = Path(tmp) / 'partial_pdr.txt'
            path.write_text('\n'.join(reduced), encoding='utf8')
            with self.assertRaisesRegex(ValueError, '1 of 2916 directed links missing'):
                intel_lab.parse_connectivity(path, require_full=True)
            self.assertEqual(len(intel_lab.parse_connectivity(path, require_full=False)), 2915)

    def test_voltage_nan_is_missing_not_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'sample.txt.gz'
            with gzip.open(p, 'wt') as f:
                f.write('2004-03-01 11:01:01.0 1 1 20 30 10 2.7\n')
                f.write('2004-03-01 11:01:01.0 1 2 20 30 10 NaN\n')
            v = intel_lab.day_voltage(str(p), p.stat().st_mtime_ns)
            self.assertEqual(v['2004-03-01'][1], 2.7)
            self.assertNotIn(2, v['2004-03-01'])

    def test_run_seed_reproducible_with_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'mote_locs.txt').write_bytes((intel_lab.DATA / 'mote_locs.txt').read_bytes())
            coord = intel_lab.locations()
            lines = []
            for i in range(1, 55):
                for j in range(55):
                    if i == j:
                        continue
                    if j == 0:
                        p = 0.68
                    else:
                        p = 0.25 + 0.6 * math.exp(-math.dist(coord[i], coord[j]) / 19.0)
                    lines.append(f'{i} {j} {p:.8f}')
            (root / 'connectivity.txt').write_text('\n'.join(lines), encoding='utf8')
            with patch.object(intel_lab, 'DATA', root):
                a = intel_lab.trial(seed=447, count=48, rounds=6)
                b = intel_lab.trial(seed=447, count=48, rounds=6)
                self.assertEqual(a, b)
                self.assertEqual(len(a['nodes']), 48)
                self.assertEqual(len(a['algorithms']), 3)
                self.assertTrue(a['paired_random_draws'])
                for name in intel_lab.ALGORITHMS:
                    run = a['algorithms'][name]
                    self.assertEqual(len(run['trace']), 6)
                    self.assertTrue(0 <= run['sensing_coverage'] <= 1)
                    self.assertTrue(0 <= run['connected_coverage'] <= 1)
                    self.assertTrue(run['connected_coverage'] <= run['sensing_coverage'])
                    for node, parent in run['parent_routes'].items():
                        self.assertIn((int(node), parent), intel_lab.parse_connectivity())
                self.assertFalse(a['dataset']['voltage_loaded'])
                self.assertNotEqual(a['sink_display']['note'], 'measured')

    def test_sink_path_rejects_cycles_missing_edges_and_invalid_pdr(self):
        parent = {1: 2, 2: 0}
        good = {(1, 2): 0.8, (2, 0): 0.9}
        self.assertEqual(intel_lab.expectation_of_path(1, parent, good), [(1, 2, 0.8), (2, 0, 0.9)])
        self.assertEqual(intel_lab.expectation_of_path(1, {1: 2, 2: 1}, {(1, 2): 0.8, (2, 1): 0.9}), [])
        self.assertEqual(intel_lab.expectation_of_path(1, {1: 2}, good), [])
        for invalid in (None, 0.0, -0.1, 1.1, float('nan'), float('inf')):
            with self.subTest(pdr=invalid):
                bad = {(1, 2): 0.8}
                if invalid is not None:
                    bad[2, 0] = invalid
                self.assertEqual(intel_lab.expectation_of_path(1, parent, bad), [])

    def test_all_three_aco_trees_use_directed_thresholded_paths(self):
        ids = (1, 2, 3, 4)
        links = {(1, 2): 0.8, (2, 0): 0.9, (1, 0): 0.05, (3, 4): 0.9, (4, 3): 0.9}
        for mode in intel_lab.ALGORITHMS:
            with self.subTest(mode=mode):
                result = intel_lab.optimize_routing(links, ids, 0.12, mode, 44053, {})
                self.assertEqual(result, intel_lab.optimize_routing(links, ids, 0.12, mode, 44053, {}))
                tree, evaluations = result
                self.assertEqual(tree, {1: 2, 2: 0})
                self.assertEqual(evaluations, 54)
                for node in tree:
                    path = intel_lab.expectation_of_path(node, tree, links)
                    self.assertTrue(path)
                    self.assertEqual(path[-1][1], 0)
                    self.assertTrue(all(p >= 0.12 for _, _, p in path))

    def test_historical_voltage_mode_does_not_load_log(self):
        with patch.object(intel_lab, 'day_voltage', side_effect=AssertionError('Unexpected voltage read')):
            historical = intel_lab.trial(seed=60000, voltage_mode='historical')
        self.assertFalse(historical['dataset']['voltage_loaded'])
        self.assertEqual(historical['dataset']['voltage_mode'], 'historical')
        expected = (202.167, 147.18, 101.804)
        for key, energy in zip(intel_lab.ALGORITHMS, expected):
            self.assertAlmostEqual(historical['algorithms'][key]['summary']['total_energy_mj_model'], energy, places=3)

    def test_measured_mode_rejects_missing_voltage_and_invalid_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('mote_locs.txt', 'connectivity.txt'):
                (root / name).write_bytes((intel_lab.DATA / name).read_bytes())
            with patch.object(intel_lab, 'DATA', root):
                with self.assertRaisesRegex(ValueError, 'Measured voltage unavailable'):
                    intel_lab.trial(voltage_mode='measured')
        with self.assertRaisesRegex(ValueError, 'Invalid voltage mode'):
            intel_lab.trial(voltage_mode='bad')

if __name__ == '__main__':
    unittest.main()
