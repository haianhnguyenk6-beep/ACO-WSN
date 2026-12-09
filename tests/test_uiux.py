"""Regression tests for three-page navigation and preserved scientific controls."""
from pathlib import Path
from html.parser import HTMLParser
import unittest
ROOT = Path(__file__).resolve().parents[1]

class Scanner(HTMLParser):

    def __init__(self):
        super().__init__()
        self.ids = []
        self.nav = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag == 'a':
            self.links.append(attrs.get('href', ''))
            if 'ux-nav-link' in attrs.get('class', ''):
                self.nav.append(attrs.get('href'))

class UITests(unittest.TestCase):

    def page(self, name):
        p = ROOT / 'templates' / name
        self.assertTrue(p.is_file())
        scan = Scanner()
        scan.feed(p.read_text(encoding='utf8'))
        self.assertEqual(len(scan.ids), len(set(scan.ids)), name)
        for route in ('/intel-lab', '/bao-cao'):
            self.assertIn(route, scan.nav)
        return scan

    def test_navigation_and_unique_ids(self):
        home = self.page('v113.html')
        for name in ('overview', 'validation-section', 'benchmark-section', 'seed-coverage-section', 'simulator-section'):
            self.assertIn(name, home.ids)
        self.assertNotIn('intel-real-dataset', home.ids)
        self.assertNotIn('research-files', home.ids)

    def test_original_controls_still_available(self):
        home = self.page('v113.html')
        intel = self.page('intel_lab.html')
        for name in ('gates', 'benchmark-source', 'benchmark-metric', 'seed-coverage-chart', 'side', 'run', 'trial-chart'):
            self.assertIn(name, home.ids)
        for name in ('intel-real-dataset', 'intel-run', 'intel-output', 'intel-topos', 'intel-seed-chart', 'intel-layout', 'intel-csv'):
            self.assertIn(name, intel.ids)

    def test_report_features_expand(self):
        report = self.page('bao_cao.html')
        for name in ('research-files', 'report-final', 'report-intel', 'report-lifetime', 'report-docs'):
            self.assertIn(name, report.ids)
        self.assertIn('/NCKH_REPORT/RAW_3_ACO.csv', report.links)
        self.assertIn('/NCKH_REPORT/BAO_CAO_3_ACO.pdf', report.links)

    def test_static_assets_present(self):
        for f in ('ux.css', 'ux.js', 'ux_report.css', 'benchmark_ui.js', 'intel_lab.js'):
            self.assertTrue((ROOT / 'assets' / f).is_file())

    def test_reports_have_navigable_links(self):
        for section in ('FINAL_SUBMISSION', 'NCKH_REPORT', 'LIFETIME_REPORT'):
            source = (ROOT / section / 'INDEX.html').read_text(encoding='utf8')
            self.assertIn('href="/"', source)
            self.assertIn('../assets/ux_report.css', source)
if __name__ == '__main__':
    unittest.main()
