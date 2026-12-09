"""Review fixes: constrained validation tables and explicit README report link."""
import unittest
import threading
from pathlib import Path
from urllib.request import urlopen
ROOT = Path(__file__).resolve().parents[1]

class AuditRegressions(unittest.TestCase):

    def test_responsive_validation_grid(self):
        css = (ROOT / 'assets' / 'modern_dashboard.css').read_text(encoding='utf8')
        self.assertIn('.cols > *{min-width:0;max-width:100%}', css)
        self.assertIn('grid-template-columns:repeat(2,minmax(0,1fr))', css)
        self.assertIn('.scroll{min-width:0;max-width:100%;overflow-x:auto}', css)

    def test_report_readme_downloadable(self):
        from app import create_server
        server = create_server(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urlopen('http://127.0.0.1:%s/README_NCKH.md' % server.server_port, timeout=10) as response:
                self.assertEqual(response.status, 200)
                self.assertIn(b'START_FOR_ALL.bat', response.read())
        finally:
            server.shutdown()
            server.server_close()
if __name__ == '__main__':
    unittest.main()
