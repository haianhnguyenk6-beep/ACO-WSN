import importlib.util
import socket
import ssl
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.request import urlopen
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('office_server', ROOT / 'src/office/server.py')
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class LocalHTTPTests(unittest.TestCase):
    def start(self, handler, **kwargs):
        http = server.BoundedHTTPServer(('127.0.0.1', 0), handler, **kwargs)
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(http.server_close)
        self.addCleanup(thread.join, 5)
        self.addCleanup(http.shutdown)
        return http

    def test_worker_cap_and_recovery(self):
        entered = threading.Event()
        release = threading.Event()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                entered.set()
                if not release.wait(5):
                    self.send_error(503)
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'ok')

        http = self.start(Handler, max_workers=1, request_timeout=3)
        url = f'http://127.0.0.1:{http.server_port}/'
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(lambda: urlopen(url, timeout=5).read())
            try:
                self.assertTrue(entered.wait(3))
                with self.assertRaises(OSError):
                    urlopen(url, timeout=3).read()
            finally:
                release.set()
            self.assertEqual(first.result(timeout=5), b'ok')
        self.assertTrue(http.worker_slots.acquire(timeout=3))
        http.worker_slots.release()
        with urlopen(url, timeout=3) as response:
            self.assertEqual(response.read(), b'ok')

    def test_tls_handshake_does_not_block_accept(self):
        try:
            import cryptography
        except ImportError:
            self.skipTest('Optional cryptography missing')
        if not 49 <= int(cryptography.__version__.split('.')[0]) < 52:
            self.skipTest('Optional cryptography outside supported range')

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'ok')

        with tempfile.TemporaryDirectory() as temp:
            cert = Path(temp)
            with patch.object(server, 'CERT', cert):
                server.create_cert()
                original = (cert / 'localhost.crt').read_bytes()
                from cryptography import x509
                from datetime import timedelta
                leaf = x509.load_pem_x509_certificate(original)
                self.assertEqual(leaf.not_valid_after_utc - leaf.not_valid_before_utc, timedelta(days=90))
                server.create_cert()
                self.assertEqual((cert / 'localhost.crt').read_bytes(), original)
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.minimum_version = ssl.TLSVersion.TLSv1_2
            tls.load_cert_chain(cert / 'localhost.crt', cert / 'localhost.key')
            trust = ssl.create_default_context(cafile=str(cert / 'localhost.crt'))
            http = self.start(Handler, tls_context=tls, max_workers=2, request_timeout=3)
            with socket.create_connection(('127.0.0.1', http.server_port), timeout=3):
                with urlopen(f'https://127.0.0.1:{http.server_port}/', context=trust, timeout=3) as response:
                    self.assertEqual(response.read(), b'ok')


if __name__ == '__main__':
    unittest.main()
