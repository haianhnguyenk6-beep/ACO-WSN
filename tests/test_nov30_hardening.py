"""Safety and compatibility checks for 30 Nov repair.

No network download occurs in these tests; voltage auto loader is patched.
"""
from __future__ import annotations
import json
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from app import create_server
CORE = Path(__file__).resolve().parents[2]
if str(CORE) not in sys.path:
    sys.path.insert(0, str(CORE))
import prepare_env

class LocalApiSecurityTest(unittest.TestCase):

    def setUp(self):
        self.http = create_server(0)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)
        self.host = f'http://127.0.0.1:{self.http.server_port}'

    def request(self, method, path='/api/intel/auto-voltage', headers=None):
        req = Request(self.host + path, data=b'' if method == 'POST' else None, method=method, headers=headers or {})
        try:
            with urlopen(req, timeout=10) as res:
                return (res.status, json.load(res))
        except HTTPError as err:
            return (err.code, json.load(err))

    def test_get_cannot_start_any_background_download(self):
        with patch('intel_voltage_auto.begin') as begin:
            code, data = self.request('GET')
            self.assertEqual(code, 405)
            begin.assert_not_called()
            self.assertIn('POST', data['error'])

    def test_local_post_is_allowed(self):
        with patch('intel_voltage_auto.begin', return_value={'state': 'ready'}) as begin:
            code, data = self.request('POST')
            self.assertEqual(code, 200)
            self.assertEqual(data['state'], 'ready')
            begin.assert_called_once_with()

    def test_host_header_rejects_dns_rebinding(self):
        with patch('intel_voltage_auto.begin') as begin:
            for method in ('GET', 'POST'):
                code, _ = self.request(method, headers={'Host': 'attacker.example'})
                self.assertEqual(code, 403)
            begin.assert_not_called()

    def test_post_origin_rejects_cross_site(self):
        with patch('intel_voltage_auto.begin') as begin:
            code, _ = self.request('POST', headers={'Origin': 'https://malicious.example'})
            self.assertEqual(code, 403)
            code, _ = self.request('POST', headers={'Sec-Fetch-Site': 'cross-site'})
            self.assertEqual(code, 403)
            begin.assert_not_called()

    def test_post_with_same_origin_is_allowed(self):
        with patch('intel_voltage_auto.begin', return_value={'state': 'ready'}) as begin:
            code, _ = self.request('POST', headers={'Origin': self.host})
            self.assertEqual(code, 200)
            begin.assert_called_once()

class PythonVersionPolicyTest(unittest.TestCase):

    def test_311_to_314_allowed(self):
        for minor in (11, 12, 13, 14):
            self.assertTrue(prepare_env.supported_python_version((3, minor)), minor)

    def test_too_old_or_unvalidated_interpreter_rejected(self):
        for version in ((3, 10), (3, 15), (2, 7)):
            self.assertFalse(prepare_env.supported_python_version(version), version)
if __name__ == '__main__':
    unittest.main()
