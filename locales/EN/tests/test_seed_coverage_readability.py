"""Presentation-only checks for readable coverage curves and precise seed deltas."""
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class SeedCoverageReadabilityTests(unittest.TestCase):

    def test_locked_coverage_has_independent_charts_and_deltas(self):
        html = (ROOT / 'templates/v113.html').read_text(encoding='utf-8')
        js = (ROOT / 'assets/benchmark_ui.js').read_text(encoding='utf-8')
        for identifier in ('seed-coverage-mode', 'seed-coverage-chart', 'seed-coverage-deltas', 'live-seed-mode', 'live-seed-chart', 'live-seed-deltas'):
            self.assertIn('id="' + identifier + '"', html)
        self.assertIn('<option value="split" selected>', html)
        self.assertIn('<option value="overlay">', html)
        self.assertIn('function singleSeedCoveragePlot(', js)
        self.assertIn('function coverageCharts(', js)
        self.assertIn('function coverageDeltaTable(', js)
        self.assertIn("$('seed-coverage-chart').innerHTML=coverageCharts(", js)
        self.assertIn("$('seed-coverage-deltas').innerHTML=coverageDeltaTable(", js)
        self.assertIn("$('live-seed-deltas').innerHTML=coverageDeltaTable(", js)
        self.assertIn('const Y=value=>T+H-(Number(value)*H)', js)

    def test_one_seed_uses_real_per_round_trace(self):
        js = (ROOT / 'assets/benchmark_ui.js').read_text(encoding='utf8')
        self.assertIn('function coverageRoundPlot(runs,kind,armList,description)', js)
        self.assertIn('function coverageRoundCharts(runs,kind,mode)', js)
        self.assertIn('runs[arm].trace.map(r=>Number(r[metric]))', js)
        self.assertIn('trialCoverage.length===1', js)
        self.assertIn('chart by round because only one seed has run', js)

    def test_sealed_datasets_do_not_come_from_exploratory_trials(self):
        js = (ROOT / 'assets/benchmark_ui.js').read_text(encoding='utf-8')
        self.assertIn('const src=lockedCoverage[split];if(!src)return;', js)
        self.assertIn("?coverageRoundCharts(latestTrial.runs,kind,$('live-seed-mode').value)", js)
        self.assertIn(":coverageCharts(trialCoverage,kind,'Latest seeds'", js)
        self.assertIn("'/api/v113/coverage_seeds?set='+split", js)
        self.assertIn('if(activeTrialSignature!==runsig){activeTrialSignature=runsig;trialCoverage=[];}', js)
if __name__ == '__main__':
    unittest.main()
