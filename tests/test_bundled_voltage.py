"""Regression checks for the real voltage file supplied by the user."""
from __future__ import annotations
import hashlib, json, threading, unittest
from pathlib import Path
from urllib.request import urlopen
from app import create_server
import intel_lab

class BundledVoltageTests(unittest.TestCase):

    def test_original_log_is_bundled_and_matches_user_upload(self):
        file = intel_lab.DATA / 'data.txt.gz'
        self.assertTrue(file.is_file())
        self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(), 'd99288c8f406ca6604d359ceaa0d8adfffa79e7095061a1e27dc4399f48c7225')
        obs = intel_lab.voltage_daily_observations()
        self.assertTrue(obs['ready'])
        self.assertEqual(obs['date_count'], 36)
        self.assertEqual(obs['days'][0]['date'], '2004-02-28')
        self.assertEqual(obs['days'][-1]['date'], '2004-04-03')
        self.assertGreater(obs['days'][0]['observed_motes'], 45)
        self.assertLess(obs['days'][-1]['observed_motes'], 5)

    def test_voltage_api_returns_real_daily_observations_without_simulating(self):
        server = create_server(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urlopen(f'http://127.0.0.1:{server.server_port}/api/intel/voltage', timeout=15) as res:
                data = json.load(res)
            self.assertTrue(data['ready'])
            self.assertEqual(len(data['days']), 36)
            self.assertEqual(data['days'][0]['date'], '2004-02-28')
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_chart_is_visible_without_running_aco(self):
        html = (Path(__file__).resolve().parents[1] / 'templates/intel_lab.html').read_text(encoding='utf8')
        pre_output = html.split('<div id="intel-output" hidden>')[0]
        after_output = html.split('<div id="intel-output" hidden>')[1].split('</div>')[0]
        self.assertIn('id="intel-voltage-chart"', html)
        self.assertNotIn('id="intel-voltage-chart"', pre_output)
        self.assertIn('id="intel-voltage-chart"', html.split('<div class="intel-limits">')[0])
        js = (Path(__file__).resolve().parents[1] / 'assets/intel_lab.js').read_text(encoding='utf8')
        self.assertIn('loadVoltage();startVoltageAuto();', js)
        self.assertNotIn('voltageChart(exp)', js)
