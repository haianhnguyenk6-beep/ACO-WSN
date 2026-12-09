import argparse
import importlib.util
import json
import shutil
import ssl
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def require(condition, label):
    if not condition:
        raise RuntimeError(label)
    print('PASS:', label, flush=True)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def get(base, path, context=None):
    with urlopen(base + path, timeout=120, context=context) as response:
        return response.read()


def rejected(base, path, code, context, **kwargs):
    try:
        with urlopen(Request(base + path, **kwargs), context=context, timeout=10):
            raise RuntimeError(f'Unexpected successful request: {path}')
    except HTTPError as exc:
        require(exc.code == code, f'{path} -> HTTP {code}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lang', required=True, choices=('VI', 'EN'))
    args = parser.parse_args()
    lang = args.lang
    destination = ROOT / '.build' / lang / f'ACO_WSN_{lang}'
    office = next(destination.rglob('Office_Addin/server.py')).parent
    boot = load('embedded_check_bootstrap', next(destination.rglob('CORE/bootstrap.py')))
    boot.prepare_paths()
    boot.verify_fast()
    import app
    original = app.create_server(0)
    thread = threading.Thread(target=original.serve_forever, daemon=True)
    thread.start()
    plain = f'http://127.0.0.1:{original.server_port}'
    secure = f'https://127.0.0.1:{5443 if lang == "VI" else 5444}'
    cert_dir = office / 'Local_TLS'
    if cert_dir.exists():
        original.shutdown()
        original.server_close()
        raise RuntimeError('Use a clean build without an existing local TLS directory')
    proc = None
    try:
        subprocess.run([sys.executable, str(office / 'server.py'), '--cert'], check=True)
        context = ssl.create_default_context(cafile=str(cert_dir / 'localhost.crt'))
        proc = subprocess.Popen([sys.executable, str(office / 'server.py'), '--lang', lang])
        for _ in range(80):
            try:
                identity = json.loads(get(secure, '/addin/identity.json', context))
                break
            except OSError:
                if proc.poll() is not None:
                    raise RuntimeError('Embedded server terminated')
                time.sleep(.25)
        else:
            raise RuntimeError('Embedded server did not start')
        require(identity['language'] == lang and identity['ready'], 'Embedded identity')
        compact = get(secure, '/addin/', context).decode()
        require('href="/"' in compact and 'id="advanced"' in compact and 'id="trace"' in compact, 'Compact controls and dashboard link')
        for path in ('/', '/v113', '/intel-lab', '/bao-cao', '/mo-hinh',
                     '/aco-tung-buoc', '/phan-tich', '/kiem-chung-thuat-toan',
                     '/assets/intel_lab.js', '/LIFETIME_REPORT/LIFETIME_SUMMARY.csv',
                     '/api/research/design', '/api/research/diagnostics',
                     '/api/intel/layout', '/api/intel/voltage', '/api/v113/results',
                     '/api/intel/factorial?seed=44053&seeds=1&count=48&pdr=0.12&radius=4&rounds=4',
                     '/api/intel/experiment?seed=44053&seeds=2&count=48&pdr=0.2&radius=5&rounds=8&voltage_mode=historical&greedy=1&hc=1',
                     '/api/v113/simulate?seed=61000&side=7&regime=aggregate_matched&traffic=surge&fault=single_relay&greedy=1&hc=1'):
            require(get(plain, path) == get(secure, path, context), f'Original/HTTPS equality: {path}')
        rejected(secure, '/api/intel/auto-voltage', 405, context, method='POST', data=b'')
        rejected(secure, '/api/research/design', 403, context, headers={'Origin': 'https://example.invalid'})
        rejected(secure, '/Local_TLS/localhost.key', 404, context)
        rejected(secure, '/api/intel/auto-voltage', 405, context)
        proof = json.loads(get(secure, '/addin/replay?dataset=syn7&greedy=1&hc=1', context))['replay']
        require(proof['verified'] and proof['matched_metrics'] == 9, 'Synthetic 7x7 HTTPS Replay')
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        original.shutdown()
        original.server_close()
        thread.join(timeout=5)
        shutil.rmtree(cert_dir, ignore_errors=True)


if __name__ == '__main__':
    main()
