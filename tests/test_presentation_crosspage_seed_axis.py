"""Regression checks for projector navigation and readable seed ticks.

No network/browser dependencies: only ensure that the shipped frontend keeps
its grouped axis and cross-page presentation contract.
"""
import unittest
from pathlib import Path
from html.parser import HTMLParser
ROOT = Path(__file__).resolve().parents[1]

class NavParser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == 'a' and 'ux-nav-link' in d.get('class', '').split():
            self.links.append(d.get('href'))

class PresentationCrossPageSeedAxisTests(unittest.TestCase):

    def test_sidebar_routes_identical_across_pages(self):
        expected = ['/', '/#validation-section', '/#benchmark-section', '/#seed-coverage-section', '/#simulator-section', '/intel-lab', '/mo-hinh', '/aco-tung-buoc', '/phan-tich', '/kiem-chung-thuat-toan', '/bao-cao']
        for page in ('v113', 'intel_lab', 'mo_hinh', 'aco_tung_buoc', 'phan_tich', 'kiem_chung_thuat_toan', 'bao_cao'):
            with self.subTest(page=page):
                parser = NavParser()
                parser.feed((ROOT / 'templates' / f'{page}.html').read_text('utf8'))
                self.assertEqual(parser.links, expected)

    def test_cross_page_presentation_persists_and_supports_selection(self):
        js = (ROOT / 'assets' / 'ux.js').read_text('utf8')
        css = (ROOT / 'assets' / 'modern_dashboard.css').read_text('utf8')
        for feature in ('window.sessionStorage', 'window.location.assign(target.href)', 'window.location.hash=target.hash', 'jumpStage.addEventListener', "window.addEventListener('hashchange'", 'rememberPresentation(flag)'):
            self.assertIn(feature, js)
        self.assertIn('.ux-stage-select', css)
        self.assertIn('body.presenting .ux-presentation-nav', css)

    def test_seed_axis_renders_subset_of_ticks_and_grid_groups(self):
        js = (ROOT / 'assets' / 'benchmark_ui.js').read_text('utf8')
        css = (ROOT / 'assets' / 'modern_dashboard.css').read_text('utf8')
        self.assertIn('function seedAxis(rows,X,top,plotH,w,h)', js)
        self.assertIn('Math.ceil(105/spacing)', js)
        self.assertIn('if((i-group.start)%stride!==0)continue;', js)
        self.assertIn('seed-group-label', js)
        self.assertIn('seed-tick', js)
        self.assertIn('svg+=seedAxis(rows,X,T,H,w,h)', js)
        self.assertIn('const values=rows.map(r=>Number(r[kind][algorithm]))', js)
        self.assertIn('.seed-group-label', css)
if __name__ == '__main__':
    unittest.main()
