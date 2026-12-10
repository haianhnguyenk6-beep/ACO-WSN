import importlib.util
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('launcher', Path(__file__).resolve().parents[1] / 'src/office/start.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class ProbeTests(unittest.TestCase):
    def test_tls_selects_only_the_trusted_local_leaf(self):
        with tempfile.TemporaryDirectory() as folder:
            here = Path(folder)
            (here / 'Local_TLS').mkdir()
            (here / 'Local_TLS/localhost.cer').write_bytes(b'EN')
            roots = [(b'VI', 'x509_asn', True)]
            with patch.object(launcher, 'HERE', here), \
                    patch.object(ssl, 'enum_certificates', return_value=roots, create=True), \
                    patch.object(ssl, 'create_default_context') as context, \
                    patch.object(launcher, 'urlopen', side_effect=OSError) as request:
                self.assertFalse(launcher.probe('EN', 5444, True))
                roots.append((b'EN', 'x509_asn', {ssl.Purpose.CLIENT_AUTH.oid}))
                self.assertFalse(launcher.probe('EN', 5444, True))
                request.assert_not_called()
                roots.append((b'EN', 'x509_asn', {ssl.Purpose.SERVER_AUTH.oid}))
                self.assertFalse(launcher.probe('EN', 5444, True))
                context.assert_called_once_with(cadata=b'EN')
                self.assertIs(request.call_args.kwargs['context'], context.return_value)
