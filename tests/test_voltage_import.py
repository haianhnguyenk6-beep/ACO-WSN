"""Regression checks for optional original Intel Lab voltage log import.

Small synthetic records are used ONLY to verify file handling; never shipped as
measured Intel Lab results.
"""
import gzip
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import intel_lab
from app import create_server

class VoltageImportTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self._data = patch.object(intel_lab, 'DATA', Path(self.temp.name))
        self._data.start()
        self.addCleanup(self._data.stop)
        self.server = create_server(0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f'http://127.0.0.1:{self.server.server_port}/api/intel/import-readings'

    def _upload(self, payload):
        req = Request(self.url, method='POST', data=payload, headers={'Content-Type': 'application/gzip'})
        with urlopen(req, timeout=15) as response:
            return json.load(response)

    def test_upload_real_format_accepts_gzip_and_voltages(self):
        rows = [f'2004-03-01 00:00:{i:02d}.000 {i} 1 21.0 40.0 3.0 {2.6 + 0.01 * i}' for i in range(10)]
        payload = gzip.compress(('\n'.join(rows) + '\n').encode())
        answer = self._upload(payload)
        self.assertEqual(answer['name'], 'data.txt.gz')
        self.assertTrue(answer['measured_voltage'])
        self.assertEqual((Path(self.temp.name) / 'data.txt.gz').read_bytes(), payload)
        values = intel_lab.day_voltage(str(Path(self.temp.name) / 'data.txt.gz'), (Path(self.temp.name) / 'data.txt.gz').stat().st_mtime_ns)
        self.assertIn('2004-03-01', values)
        self.assertAlmostEqual(values['2004-03-01'][1], 2.645, places=3)

    def test_invalid_upload_does_not_replace_previous_valid_file(self):
        rows = [f'2004-03-01 00:00:{i:02d}.000 {i} 2 21.0 40.0 3.0 {2.7 + i * 0.002}' for i in range(8)]
        content = gzip.compress(('\n'.join(rows) + '\n').encode())
        self._upload(content)
        original = (Path(self.temp.name) / 'data.txt.gz').read_bytes()
        for bad in [b'not a gzip archive' * 7, gzip.compress(b'hello world' * 35)]:
            with self.assertRaises(HTTPError) as e:
                self._upload(bad)
            self.assertEqual(e.exception.code, 400)
            self.assertEqual((Path(self.temp.name) / 'data.txt.gz').read_bytes(), original)

    def test_oversized_request_is_rejected(self):
        req = Request(self.url, method='POST', data=b'!', headers={'Content-Type': 'application/gzip', 'Content-Length': '50000001'})
        with self.assertRaises(HTTPError) as e:
            urlopen(req, timeout=15)
        self.assertEqual(e.exception.code, 413)
    def test_bounded_reader_rejects_long_line_and_total_limit(self):
        path = Path(self.temp.name) / 'bounded.gz'
        path.write_bytes(gzip.compress(b'x' * 65537))
        with self.assertRaisesRegex(ValueError, 'line limit'):
            list(intel_lab.voltage_lines(path))
        path.write_bytes(gzip.compress(b'abc\n' * 5))
        with self.assertRaisesRegex(ValueError, 'line limit'):
            list(intel_lab.voltage_lines(path, max_raw=12))

    def test_long_line_upload_preserves_previous_file(self):
        prior = Path(self.temp.name) / 'data.txt.gz'
        prior.write_bytes(b'unchanged')
        payload = gzip.compress(b'x' * 100000)
        with self.assertRaises(HTTPError) as error:
            self._upload(payload)
        self.assertEqual(error.exception.code, 400)
        self.assertEqual(prior.read_bytes(), b'unchanged')

if __name__ == '__main__':
    unittest.main()
