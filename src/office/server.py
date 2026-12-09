"""Local HTTPS content add-in. Delegates to the original read-only simulation API."""
import argparse, datetime, importlib.util, os, ssl, sys, hashlib
from pathlib import Path
from urllib.parse import urlsplit
from http.server import ThreadingHTTPServer
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CERT = HERE / 'Local_TLS'

def create_cert():
    from cryptography import x509
    from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    import ipaddress
    CERT.mkdir(exist_ok=True)
    if (CERT / 'localhost.crt').exists() and (CERT / 'localhost.key').exists():
        c = x509.load_pem_x509_certificate((CERT / 'localhost.crt').read_bytes())
        now = datetime.datetime.now(datetime.timezone.utc)
        if not c.not_valid_before_utc <= now < c.not_valid_after_utc:
            raise SystemExit('Local certificate expired or not yet valid. Run REMOVE_LOCAL_CERT.bat, remove Local_TLS, then rerun setup.')
        key = serialization.load_pem_private_key((CERT / 'localhost.key').read_bytes(), password=None)
        if key.public_key().public_numbers() != c.public_key().public_numbers():
            raise SystemExit('Local certificate/key mismatch. Remove old trust and regenerate via setup.')
        (CERT / 'localhost.cer').write_bytes(c.public_bytes(serialization.Encoding.DER))
        print('Existing certificate retained.')
        return
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'ACO WSN local demo localhost')])
    now = datetime.datetime.now(datetime.timezone.utc)
    c = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=90)).add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost'), x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), critical=False).add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True).add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False).add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=True, data_encipherment=False, key_agreement=False, key_cert_sign=False, crl_sign=False, encipher_only=None, decipher_only=None), critical=True).sign(key, hashes.SHA256())
    (CERT / 'localhost.key').write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    os.chmod(CERT / 'localhost.key', 384)
    (CERT / 'localhost.crt').write_bytes(c.public_bytes(serialization.Encoding.PEM))
    (CERT / 'localhost.cer').write_bytes(c.public_bytes(serialization.Encoding.DER))
    print('Created local 90-day certificate. Trust only on this PC. Never distribute private key.')

def serve(lang, use_http=False):
    project = ROOT / f'Demo_Original_{lang}' / 'ACO_WSN_BAI_TAP_LON_ONE_START'
    path = project / 'CORE' / 'bootstrap.py'
    spec = importlib.util.spec_from_file_location('original_bootstrap', path)
    boot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(boot)
    boot.prepare_paths()
    boot.verify_fast()
    import app
    port = (5453 if lang == 'VI' else 5454) if use_http else 5443 if lang == 'VI' else 5444
    allowed = {'/api/health', '/api/intel/experiment', '/api/v113/simulate'}

    class ContentHandler(app.Handler):

        def do_POST(self):
            if use_http:
                return super().do_POST()
            return self.send_json({'error': 'Read-only add-in'}, 405)

        def do_GET(self):
            if not self._allowed_local_host():
                return self.send_json({'error': 'Local only'}, 403)
            path = urlsplit(self.path).path
            if path in ('/addin/', '/addin/index.html') or (path == '/' and (not use_http)):
                page = (HERE / 'index.html').read_text(encoding='utf-8').replace('__LANG__', lang)
                if use_http:
                    label = 'Dashboard / Kiểm chứng / Báo cáo' if lang == 'VI' else 'Dashboard / Validation / Reports'
                    page = page.replace('</header>', f'<a style="color:white;padding:4px" href="/">{label}</a></header>')
                return self.send_data(page.encode('utf-8'), 'text/html; charset=utf-8')
            if path == '/addin/identity.json':
                return self.send_json({'application': 'ACO-WSN-content', 'language': lang, 'package': hashlib.sha256(str(ROOT).encode()).hexdigest(), 'ready': True})
            if path == '/addin/icon.png':
                return self.send_data((HERE / 'icon.png').read_bytes(), 'image/png')
            if path == '/addin/ui.js':
                return self.send_data((HERE / 'ui.js').read_bytes(), 'text/javascript; charset=utf-8')
            if use_http and path.startswith('/saved/'):
                name = path.removeprefix('/saved/')
                allowed_saved = {f'Interactive_{lang}.html', 'intel48_saved.csv', 'intel54_saved.csv', 'syn5_saved.csv', 'syn7_saved.csv'}
                if name not in allowed_saved:
                    return self.send_json({'error': 'Unknown saved artifact'}, 404)
                target = ROOT / 'Demo' / name
                mime = 'text/html; charset=utf-8' if name.endswith('.html') else 'text/csv; charset=utf-8'
                return self.send_data(target.read_bytes(), mime)
            if path in allowed:
                if self.headers.get('Sec-Fetch-Site', '').lower() == 'cross-site':
                    return self.send_json({'error': 'Cross-site API requests are not allowed'}, 403)
                return super().do_GET()
            if use_http:
                if path.startswith('/api/') and self.headers.get('Sec-Fetch-Site', '').lower() == 'cross-site':
                    return self.send_json({'error': 'Cross-site API requests are not allowed'}, 403)
                return super().do_GET()
            return self.send_json({'error': 'Not available in add-in'}, 404)
    http = ThreadingHTTPServer(('127.0.0.1', port), ContentHandler)
    if not use_http:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(CERT / 'localhost.crt', CERT / 'localhost.key')
        http.socket = ctx.wrap_socket(http.socket, server_side=True)
    print(f"LIVE {lang} {('http' if use_http else 'https')}://localhost:{port}/addin/", flush=True)
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http.server_close()
if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--cert', action='store_true')
    p.add_argument('--http', action='store_true')
    p.add_argument('--lang', choices=['VI', 'EN'], default='VI')
    args = p.parse_args()
    if args.cert:
        create_cert()
    else:
        serve(args.lang, args.http)
