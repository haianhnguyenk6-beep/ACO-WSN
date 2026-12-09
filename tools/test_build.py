import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import build


class BuildLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        files = {
            'input.txt': 'first',
            'path_map.json': json.dumps({'FINAL_SUBMISSION': 'OUTPUT/FINAL'}),
            'manifest.json': json.dumps({'sha256_files': {'input.txt': ''}}),
            'deck.pptx': 'original',
            'start.bat': 'echo demo',
        }
        for name, value in files.items():
            (self.root / name).write_text(value, encoding='utf-8')
        self.mapping = {
            'Project/CORE/ENGINE/input.txt': 'input.txt',
            'Project/CORE/path_map.json': 'path_map.json',
            'Project/OUTPUT/FINAL/DELIVERY_MANIFEST.json': 'manifest.json',
            'Project/Presentation_EN.pptx': 'deck.pptx',
            'START_FOR_ALL.bat': 'start.bat',
        }
        (self.root / 'build_map.json').write_text(json.dumps({'EN': self.mapping}), encoding='utf-8')
        locked = self.root / 'research/locked'
        locked.mkdir(parents=True)
        (locked / 'policy.py').write_text('x = 1', encoding='utf-8')
        (locked / 'SHA256.json').write_text(json.dumps({'policy.py': build.digest(locked / 'policy.py')}))
        for name, value in [('ROOT', self.root), ('require_stopped', lambda lang: None)]:
            mock = patch.object(build, name, value)
            mock.start()
            self.addCleanup(mock.stop)

    def test_cache_and_rebuild(self):
        destination, engine = build.build('EN', ensure=True)
        stamp = destination / '.source_fingerprint'
        previous = stamp.read_text()
        self.assertEqual(build.build('EN', ensure=True)[0], destination)
        self.assertFalse(list(destination.parent.glob('.previous-*')))
        (self.root / 'input.txt').write_text('second')
        build.build('EN', ensure=True)
        self.assertNotEqual(stamp.read_text(), previous)
        self.assertEqual((engine / 'input.txt').read_text(), 'second')
        self.assertEqual(len(list(destination.parent.glob('.previous-*'))), 1)

    def test_preserve_local_state_without_exporting_it(self):
        destination, _ = build.build('EN')
        tls = destination / 'Project/Office_Addin/Local_TLS'
        tls.mkdir(parents=True)
        (tls / 'localhost.key').write_text('test marker only')
        deck = destination / 'Project/Presentation_EN.pptx'
        deck.write_text('local edit')
        build.build('EN')
        self.assertEqual((tls / 'localhost.key').read_text(), 'test marker only')
        backup = next(destination.parent.glob('.previous-*'))
        self.assertEqual((backup / 'Project/Presentation_EN.pptx').read_text(), 'local edit')
        self.assertEqual(deck.read_text(), 'original')
        build.archive('EN', destination)
        with zipfile.ZipFile(self.root / 'dist/ACO_WSN_EN.zip') as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()), {f'ACO_WSN_EN/{n}' for n in self.mapping})

    def test_locked_source_rejected(self):
        destination, _ = build.build('EN')
        (self.root / 'research/locked/policy.py').write_text('x = 2')
        with self.assertRaisesRegex(RuntimeError, 'Locked research source changed'):
            build.build('EN', ensure=True)
        self.assertTrue((destination / 'START_FOR_ALL.bat').is_file())

    def test_verify_before_archive(self):
        with patch.object(build, 'build', return_value=(Path('demo'), Path('engine'))), \
             patch.object(build, 'verify', side_effect=RuntimeError('test failed')), \
             patch.object(build, 'archive') as archive, \
             patch('sys.argv', ['build.py', '--lang', 'EN', '--zip']):
            with self.assertRaisesRegex(RuntimeError, 'test failed'):
                build.main()
            archive.assert_not_called()


if __name__ == '__main__':
    unittest.main()
