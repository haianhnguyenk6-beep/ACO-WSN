import json, re, threading, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen
from urllib.error import HTTPError
from app import create_server
ROOT = Path(__file__).resolve().parents[1]

class FinalUICleanup(unittest.TestCase):

    def test_no_archival_names_in_display(self):
        for path in [ROOT / 'templates/kiem_chung_thuat_toan.html', ROOT / 'assets/research_diagnostics.js', ROOT / 'FINAL_SUBMISSION/GIAI_THICH_KIEM_CHUNG.html', ROOT / 'FINAL_SUBMISSION/GIAI_THICH_KIEM_CHUNG.md']:
            self.assertNotRegex(path.read_text(encoding='utf8'), '\\bV(?:69|105|110|113)\\b|Audited Joint ACO', str(path))
        self.assertIn('if(!key) continue', (ROOT / 'assets/research_diagnostics.js').read_text(encoding='utf8'))

    def test_missing_numpy_status(self):
        server = create_server(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f'http://127.0.0.1:{server.server_port}'
        try:
            with patch('app.numpy_ready', return_value=False):
                with urlopen(base + '/api/health') as res:
                    self.assertFalse(json.load(res)['synthetic_ready'])
                with self.assertRaises(HTTPError) as ctx:
                    urlopen(base + '/api/v113/simulate')
                self.assertEqual(ctx.exception.code, 503)
                self.assertIn('NumPy', json.load(ctx.exception)['error'])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
