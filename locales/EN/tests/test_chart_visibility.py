"""Presentation regression checks: algorithm traces stay separate and paired."""
from pathlib import Path
import shutil
import subprocess
import unittest
ROOT = Path(__file__).resolve().parents[1]

class ChartVisibilityTests(unittest.TestCase):

    def test_split_mode_is_default_and_overlay_remains_available(self):
        html = (ROOT / 'templates/v113.html').read_text(encoding='utf-8')
        self.assertIn('id="trial-chart-mode"', html)
        self.assertIn('<option value="split" selected>', html)
        self.assertIn('<option value="overlay">', html)
        self.assertIn('the same Y-axis scale', html)

    @unittest.skipUnless(shutil.which('node'), 'Optional JavaScript rendering test requires Node.js')
    def test_chart_renders_all_arms_without_manipulating_values(self):
        subprocess.run([shutil.which('node'), str(ROOT / 'tests' / 'trial_plot_check.cjs')], cwd=ROOT, check=True, timeout=15)
if __name__ == '__main__':
    unittest.main()
