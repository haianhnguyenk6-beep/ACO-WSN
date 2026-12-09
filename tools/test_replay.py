import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('office_server', ROOT / 'src/office/server.py')
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class ReplayGuardTests(unittest.TestCase):
    def test_hash_rejects_changed_or_missing_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'data'
            path.write_bytes(b'original')
            digest = hashlib.sha256(b'original').hexdigest()
            self.assertEqual(server.checked_hash(path, digest), digest)
            path.write_bytes(b'changed')
            with self.assertRaises(server.ReplayMismatch):
                server.checked_hash(path, digest)
            path.unlink()
            with self.assertRaises(server.ReplayMismatch):
                server.checked_hash(path, digest)

    def test_reference_and_measured_input_hashes(self):
        for dataset, digest in server.REPLAY_REFERENCES.items():
            with self.subTest(dataset=dataset):
                server.checked_hash(ROOT / 'resources/demo' / f'{dataset}_saved.csv', digest)
        for name, digest in server.REPLAY_INPUTS.items():
            with self.subTest(name=name):
                server.checked_hash(ROOT / 'datasets/intel_lab' / name, digest)

    def test_origin_scheme_and_port(self):
        for use_http, port, scheme in [(True, 5453, 'http'), (False, 5443, 'https')]:
            for headers, allowed in [
                ({}, True),
                ({'Origin': f'{scheme}://localhost:{port}'}, True),
                ({'Origin': f'{scheme}://127.0.0.1:{port}'}, True),
                ({'Origin': f'{scheme}://localhost:{port + 1}'}, False),
                ({'Origin': 'null'}, False),
                ({'Origin': 'https://example.com'}, False),
                ({'Sec-Fetch-Site': 'cross-site'}, False),
                ({'Sec-Fetch-Site': 'same-site'}, False),
                ({'Sec-Fetch-Site': 'same-origin'}, True),
            ]:
                with self.subTest(headers=headers, port=port):
                    self.assertEqual(server.allowed_api_request(headers, port, use_http), allowed)

    def test_invalid_config_does_not_start_simulation(self):
        import sys
        from types import SimpleNamespace
        for q in [
            {'dataset': ['unknown'], 'greedy': ['0'], 'hc': ['0']},
            {'dataset': ['intel48'], 'greedy': ['legacy'], 'hc': ['0']},
            {'dataset': ['intel48'], 'greedy': ['0']},
        ]:
            app = SimpleNamespace(validated_query=lambda *args: q)
            with patch.dict(sys.modules, {'intel_lab': SimpleNamespace()}):
                with self.assertRaises(ValueError):
                    server.replay(app, '')


if __name__ == '__main__':
    unittest.main()
