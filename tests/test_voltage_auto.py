"""Fixtures are synthetic ONLY within this test; none are bundled as Intel data."""
from __future__ import annotations
import gzip, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import intel_voltage_auto as auto
from intel_lab import day_voltage

class TestVoltageAuto(unittest.TestCase):

    def test_validated_download_without_fake_bundled_log(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            raw = ''.join((f'2004-03-01 10:00:00.000 {i} {i % 54 + 1} 20 20 100 2.70\n' for i in range(30)))

            def mock_download(_url, target):
                with gzip.open(target, 'wb') as out:
                    out.write(raw.encode())
                return target.stat().st_size
            with patch.object(auto, 'DATA', tmp), patch.object(auto, 'TARGET', tmp / 'data.txt.gz'), patch.object(auto, 'PROVENANCE', tmp / 'VOLTAGE_SOURCE.json'), patch.object(auto, 'SOURCES', (('Test synthetic source', 'https://example.invalid/sample.gz', 'gzip'),)), patch.object(auto, '_transfer', side_effect=mock_download):
                auto._worker()
                self.assertEqual(auto.state()['state'], 'ready')
                meta = json.loads((tmp / 'VOLTAGE_SOURCE.json').read_text())
                self.assertEqual(meta['valid_voltage_records'], 30)
                self.assertEqual(meta['dates'], 1)
                self.assertEqual(len(day_voltage(str(tmp / 'data.txt.gz'), (tmp / 'data.txt.gz').stat().st_mtime_ns)), 1)

    def test_bad_source_is_not_claimed_as_downloaded(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)

            def bad_download(_url, path):
                path.write_bytes(b'not a gzip archive')
                return 18
            with patch.object(auto, 'DATA', tmp), patch.object(auto, 'TARGET', tmp / 'data.txt.gz'), patch.object(auto, 'PROVENANCE', tmp / 'VOLTAGE_SOURCE.json'), patch.object(auto, 'SOURCES', (('bad', 'https://example.invalid/bad', 'gzip'),)), patch.object(auto, '_transfer', side_effect=bad_download):
                auto._worker()
                self.assertEqual(auto.state()['state'], 'failed')
                self.assertFalse((tmp / 'data.txt.gz').exists())
