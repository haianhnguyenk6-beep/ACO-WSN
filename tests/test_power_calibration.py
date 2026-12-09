import unittest, tempfile, pathlib
import calibrate_power

class PowerCalTests(unittest.TestCase):

    def test_measured_integration_units(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / 'trace.csv'
            p.write_text('time_s,node_id,voltage_v,current_ma,state\n0,1,3,10,tx\n1,1,3,10,tx\n2,1,3,10,sleep\n', encoding='utf8')
            a = calibrate_power.integrate(p)
            self.assertAlmostEqual(a['total_measured_energy_mj'], 60.0)
            self.assertEqual(a['nodes'], 1)

    def test_missing_interval_not_interpolated(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / 'trace.csv'
            p.write_text('time_s,node_id,voltage_v,current_ma,state\n0,1,3,10,tx\n10,1,3,10,sleep\n', encoding='utf8')
            a = calibrate_power.integrate(p)
            self.assertEqual(a['total_measured_energy_mj'], 0)
            self.assertEqual(a['discarded_long_gap_count'], 1)
if __name__ == '__main__':
    unittest.main()
