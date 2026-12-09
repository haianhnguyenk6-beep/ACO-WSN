"""Audit regression tests: never alter frozen experimental output."""
import csv, hashlib, json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def rows(path):
    with (ROOT / path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

class FinalAuditTests(unittest.TestCase):

    def test_frozen_source_fingerprint(self):
        p = json.loads((ROOT / 'data/intel_lab/PDR_PROVENANCE.json').read_text())
        dig = hashlib.sha256((ROOT / 'data/intel_lab/connectivity.txt').read_bytes()).hexdigest()
        self.assertEqual(p['bundled_connectivity_sha256'], dig)

    def test_main_rows_and_five_arms(self):
        r = rows('NCKH_REPORT/RAW_RESULTS.csv')
        self.assertEqual(len(r), 2880)
        self.assertEqual(len(set(((x['split'], x['motes'], x['scenario'], x['seed']) for x in r))), 576)
        self.assertEqual(len(set((x['algorithm_key'] for x in r))), 5)

    def test_lifetime_rows_and_split(self):
        r = rows('LIFETIME_REPORT/LIFETIME_RAW.csv')
        self.assertEqual(len(r), 960)
        self.assertFalse(set((x['seed'] for x in r if x['split'] == 'development')) & set((x['seed'] for x in r if x['split'] == 'holdout')))

    def test_sink_rx_sensitivity_formula(self):
        r = [x for x in rows('NCKH_REPORT/RAW_RESULTS.csv') if x['split'] == 'holdout' and x['motes'] == '48' and (x['scenario'] == 'base') and (x['algorithm_key'] == 'reactive_aco')]
        import statistics
        sink = statistics.mean((0.045 * int(x['delivered_packets']) for x in r))
        corrected = statistics.mean((float(x['energy_mj']) - 0.045 * int(x['delivered_packets']) for x in r))
        self.assertAlmostEqual(sink, 30.1434375, places=6)
        self.assertAlmostEqual(corrected, 174.343875, places=6)

    def test_final_statistical_output_exists(self):
        p = ROOT / 'FINAL_SUBMISSION/AUDIT_VERIFICATION.json'
        if not p.exists():
            self.skipTest('audit not yet generated')
        x = json.loads(p.read_text())
        self.assertEqual(x['outputs']['primary_comparisons'], 72)
        self.assertEqual(x['primary']['configurations'], 576)
if __name__ == '__main__':
    unittest.main()
