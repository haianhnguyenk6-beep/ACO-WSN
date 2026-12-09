"""Local HTTPS content add-in. Delegates to the original read-only simulation API."""
import argparse, datetime, importlib.util, os, ssl, sys, hashlib
from pathlib import Path
from threading import BoundedSemaphore
from urllib.parse import urlsplit
from http.server import ThreadingHTTPServer
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CERT = HERE / 'Local_TLS'

REPLAY_INPUTS = {
    'connectivity.txt': '25d51e64a3d4f554e84b282826c95724ca864521697d08d15e2b20a8b49ba16e',
    'mote_locs.txt': '3865c0263110c24c40e3377690cecaa552e0575cf56cdb9f5f8bd17130b6bf04',
    'data.txt.gz': 'd99288c8f406ca6604d359ceaa0d8adfffa79e7095061a1e27dc4399f48c7225',
}
REPLAY_REFERENCES = {
    'intel48': '6ed18294b48212f796edd5fe078b3d013f0fc6915b9e24a1b4589e1b0f5ad8a0',
    'intel54': '0e8e9cd5aaac7397cb726f066548dcfb9ef77b24167afef184cb6c4c4294800f',
    'syn5': 'afc5b315f01ab019b297d5c5ad1925237fff6c9a5f9bd91b5bd9c39f247c25a8',
    'syn7': 'd6f57976b10ac35c5142e77028519d50e5e7e79d2e4dd5850f7d74385a6663df',
}


class BoundedHTTPServer(ThreadingHTTPServer):
    request_queue_size = 16
    daemon_threads = True

    def __init__(self, address, handler, tls_context=None, max_workers=8, request_timeout=20):
        self.tls_context = tls_context
        self.worker_slots = BoundedSemaphore(max_workers)
        self.request_timeout = request_timeout
        super().__init__(address, handler)

    def get_request(self):
        conn, address = super().get_request()
        try:
            conn.settimeout(self.request_timeout)
            if self.tls_context is not None:
                conn = self.tls_context.wrap_socket(conn, server_side=True, do_handshake_on_connect=False)
            return conn, address
        except Exception:
            conn.close()
            raise

    def process_request(self, request, client_address):
        if not self.worker_slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.worker_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.worker_slots.release()


class ReplayMismatch(ValueError):
    pass


def checked_hash(path, expected):
    digest = hashlib.sha256()
    try:
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
    except OSError as exc:
        raise ReplayMismatch(f'Replay input unavailable: {path.name}') from exc
    if digest.hexdigest() != expected:
        raise ReplayMismatch(f'Replay checksum mismatch: {path.name}. Restore the bundled file or use Single run.')
    return expected


def replay(app, query):
    import csv
    import math
    import intel_lab
    q = app.validated_query(query, {'dataset', 'greedy', 'hc', 'routing_trace'})
    if not {'dataset', 'greedy', 'hc'} <= set(q):
        raise ValueError('Replay requires dataset, greedy and hc')
    dataset, greedy, hc = (q[key][0] for key in ('dataset', 'greedy', 'hc'))
    if dataset not in REPLAY_REFERENCES or greedy not in ('0', '1') or hc not in ('0', '1'):
        raise ValueError('Invalid replay configuration')
    reference = ROOT / 'Demo' / f'{dataset}_saved.csv'
    reference_sha = checked_hash(reference, REPLAY_REFERENCES[dataset])
    intel = dataset.startswith('intel')
    trace_flag = q.get('routing_trace', ['0'])[0]
    if trace_flag not in ('0', '1') or (intel and trace_flag == '1'):
        raise ValueError('Routing snapshots are available for Synthetic only')
    seed = 61000 if dataset == 'syn7' else 44053
    input_hashes = {}
    if intel:
        input_hashes = {name: checked_hash(intel_lab.DATA / name, expected) for name, expected in REPLAY_INPUTS.items()}
        result = intel_lab.trials(start=seed, seeds=4, count=int(dataset[5:]), min_pdr=0.12, radius=4, rounds=24, greedy=greedy == '1', hill_climbing=hc == '1', voltage_mode='measured')
        for name, expected in input_hashes.items():
            checked_hash(intel_lab.DATA / name, expected)
        if len(result['trials']) != 4 or any(not row['dataset']['voltage_loaded'] for row in result['trials']):
            raise ReplayMismatch('Measured-voltage replay did not load all four trials')
        metrics = {}
        for key in intel_lab.ALGORITHMS:
            summaries = [row['algorithms'][key]['summary'] for row in result['trials']]
            metrics[intel_lab.NAMES[key]] = {label: scale * sum(row[field] for row in summaries) / 4 for label, field, scale in [('Energy_mJ', 'total_energy_mj_model', 1), ('Coverage_pct', 'mean_connected_coverage', 100), ('Demand_delivery_pct', 'mean_delivery_over_potential', 100)]}
    else:
        result = app.simulate_once({'seed': [str(seed)], 'side': [dataset[-1]], 'regime': ['aggregate_matched'], 'traffic': ['surge'], 'fault': ['single_relay'], 'greedy': [greedy], 'hc': [hc], **({'routing_trace': ['1']} if trace_flag == '1' else {})})
        metrics = {intel_lab.NAMES[name]: {'Energy_mJ': result['runs'][key]['energy_mj'], 'Packets_received': result['runs'][key]['delivered'], 'Post_event_coverage_pct': 100 * result['runs'][key]['mean_post_connected_coverage']} for name, key in zip(intel_lab.ALGORITHMS, ('v69', 'v105', 'v113'))}
    checked_hash(reference, reference_sha)
    with reference.open(encoding='utf-8-sig', newline='') as stream:
        rows = [row for row in csv.DictReader(stream) if row['Greedy'] == ('ON' if greedy == '1' else 'OFF') and row['Hill Climbing'] == ('ON' if hc == '1' else 'OFF')]
    if len(rows) != 3 or {row['ACO'] for row in rows} != set(metrics):
        raise ReplayMismatch('Invalid reference rows')
    for row in rows:
        for field, actual in metrics[row['ACO']].items():
            expected = float(row[field])
            if not math.isfinite(actual) or abs(actual - expected) > 0.005001:
                raise ReplayMismatch(f'Replay differs from slide: {row["ACO"]} / {field}')
    result['replay'] = {'verified': True, 'dataset': dataset, 'seed_start': seed, 'seed_count': 4 if intel else 1, 'voltage_mode': 'measured' if intel else 'not_applicable', 'reference_sha256': reference_sha, 'input_sha256': input_hashes, 'matched_metrics': 9}
    return result


def allowed_api_request(headers, port, use_http):
    scheme = 'http' if use_http else 'https'
    origin = headers.get('Origin')
    if origin is not None and origin not in (f'{scheme}://localhost:{port}', f'{scheme}://127.0.0.1:{port}'):
        return False
    return headers.get('Sec-Fetch-Site', '').lower() not in ('cross-site', 'same-site')


def create_cert():
    import cryptography
    if not 49 <= int(cryptography.__version__.split('.')[0]) < 52:
        raise SystemExit('Embedded setup requires cryptography >=49,<52. Update the local dependency.')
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

    simulation_slot = BoundedSemaphore(1)

    class ContentHandler(app.Handler):

        def setup(self):
            self.request.settimeout(20)
            super().setup()

        def do_POST(self):
            if not self._allowed_local_host() or not allowed_api_request(self.headers, port, use_http):
                return self.send_json({'error': 'Local same-origin requests only'}, 403)
            if not use_http:
                return self.send_json({'error': 'Read-only add-in'}, 405)
            if not simulation_slot.acquire(blocking=False):
                return self.send_json({'error': 'Another simulation is running'}, 429)
            try:
                return super().do_POST()
            finally:
                simulation_slot.release()

        def do_GET(self):
            if not self._allowed_local_host():
                return self.send_json({'error': 'Local only'}, 403)
            path = urlsplit(self.path).path
            if path.startswith('/api/') or path == '/addin/replay':
                if not allowed_api_request(self.headers, port, use_http):
                    return self.send_json({'error': 'Local same-origin requests only'}, 403)
                if path == '/api/health':
                    return super().do_GET()
                if not simulation_slot.acquire(blocking=False):
                    return self.send_json({'error': 'Another simulation is running'}, 429)
                try:
                    if path == '/addin/replay':
                        try:
                            return self.send_json(replay(app, urlsplit(self.path).query))
                        except ReplayMismatch as exc:
                            return self.send_json({'error': str(exc)}, 409)
                        except (ValueError, TypeError) as exc:
                            return self.send_json({'error': str(exc)}, 400)
                        except Exception as exc:
                            print('Replay failed:', repr(exc), file=sys.stderr)
                            return self.send_json({'error': 'Replay failed; see local console'}, 500)
                    return super().do_GET()
                finally:
                    simulation_slot.release()
            if path in ('/addin/', '/addin/index.html'):
                page = (HERE / 'index.html').read_text(encoding='utf-8').replace('__LANG__', lang)
                label = 'Dashboard gốc / Kiểm chứng / Báo cáo' if lang == 'VI' else 'Original dashboard / Validation / Reports'
                page = page.replace('</header>', f'<a style="color:white;padding:4px" href="/">{label}</a></header>')
                if not use_http:
                    notice = 'HTTPS chỉ đọc: tải hoặc nhập dữ liệu bằng Live Demo HTTP.' if lang == 'VI' else 'HTTPS read-only: use the HTTP Live Demo to import or download data.'
                    page = page.replace('</header>', '</header><p role="note">' + notice + '</p>')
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
            return super().do_GET()
    ctx = None
    if not use_http:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(CERT / 'localhost.crt', CERT / 'localhost.key')
    http = BoundedHTTPServer(('127.0.0.1', port), ContentHandler, tls_context=ctx)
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
