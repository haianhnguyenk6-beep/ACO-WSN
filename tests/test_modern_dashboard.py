"""Visual layer: navigation and interactive science controls stay intact."""
from pathlib import Path
from html.parser import HTMLParser
import unittest
from app import create_server
from urllib.request import urlopen
ROOT = Path(__file__).resolve().parents[1]

class DashboardModernTests(unittest.TestCase):

    def test_modern_css_and_three_pages(self):
        style = (ROOT / 'assets' / 'modern_dashboard.css').read_text('utf8')
        self.assertIn('--bg:#f5f7fc', style)
        self.assertIn('.ux-sidebar', style)
        for page in ('v113.html', 'intel_lab.html', 'bao_cao.html'):
            src = (ROOT / 'templates' / page).read_text('utf8')
            self.assertIn('/assets/modern_dashboard.css', src)
            self.assertIn('ux-workbar', src)
            self.assertIn('ux-sidebar', src)

    def test_preserve_start_and_scientific_controls(self):
        home = (ROOT / 'templates' / 'v113.html').read_text('utf8')
        intel = (ROOT / 'templates' / 'intel_lab.html').read_text('utf8')
        report = (ROOT / 'templates' / 'bao_cao.html').read_text('utf8')
        for item in ('id="run"', 'id="benchmark-chart"', 'id="seed-coverage-chart"', 'id="side"'):
            self.assertIn(item, home)
        self.assertIn('id="intel-run"', intel)
        self.assertIn('id="report-final"', report)
        self.assertIn('id="report-intel"', report)
        self.assertIn('id="report-lifetime"', report)
        self.assertIn('id="report-docs"', report)

    def test_new_stylesheet_served(self):
        server = create_server(0)
        import threading
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            with urlopen(f'http://127.0.0.1:{server.server_port}/assets/modern_dashboard.css', timeout=5) as f:
                self.assertEqual(f.status, 200)
                self.assertIn('color-scheme:light', f.read().decode('utf8'))
        finally:
            server.shutdown()
            server.server_close()
            t.join(timeout=5)
if __name__ == '__main__':
    unittest.main()
