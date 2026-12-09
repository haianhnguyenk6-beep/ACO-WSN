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


def check_snapshots(payload):
    edges = {tuple(sorted(edge)) for edge in payload['geometry']['edges']}
    traces = payload['routing_trace']
    require(set(traces) == {'v69', 'v105', 'v113'}, 'Three ACO routing traces')
    for arm, snapshots in traces.items():
        rows = payload['runs'][arm]['trace']
        if len(snapshots) != len(rows):
            raise RuntimeError('Routing snapshot count differs from simulation')
        for snapshot, row in zip(snapshots, rows):
            parents = {int(n): p for n, p in snapshot['parents'].items()}
            alive = set(snapshot['alive'])
            connected = set(snapshot['connected'])
            awake = set(snapshot['awake'])
            if not (snapshot['round'] == row['round'] and len(alive) == row['alive'] and len(awake) == row['awake_sensors'] and connected <= alive and awake <= alive):
                raise RuntimeError('Routing snapshot inconsistent with simulator')
            if any(tuple(sorted((n, p))) not in edges for n, p in parents.items()):
                raise RuntimeError('Invalid radio edge in route snapshot')
            for n in connected:
                seen = set()
                while n:
                    if n not in alive or n not in parents or n in seen:
                        raise RuntimeError('Connected node has no live acyclic path to Sink')
                    seen.add(n)
                    n = parents[n]
    require(True, 'All 132 end-of-round snapshots agree with engine and topology')


def svg_attributes(page, selector, attribute):
    # Read through Playwright's locator protocol instead of serializing arrays
    # in a page whose modern built-ins are intentionally disabled.
    nodes = page.locator(selector)
    values = [nodes.nth(i).get_attribute(attribute) for i in range(nodes.count())]
    require(all(value is not None for value in values), f'SVG attributes present: {attribute}')
    return values


def browser_check(secure, plain, context, legacy=False):
    from playwright.sync_api import sync_playwright
    import csv
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            # Only the browser smoke test bypasses the test certificate trust prompt.
            # The urllib HTTPS checks above validate the exact test certificate.
            page = browser.new_page(ignore_https_errors=True, accept_downloads=True, viewport={'width': 1000, 'height': 440})
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            if legacy:
                page.add_init_script("""Object.defineProperty(document, 'documentMode', {value:11});
                    window.fetch = undefined;
                    Object.entries = undefined;
                    Number.isFinite = undefined;
                    Number.isInteger = undefined;
                    Element.prototype.replaceChildren = undefined;
                    Element.prototype.append = undefined;
                    navigator.msSaveOrOpenBlob = function (blob, filename) { window.acoSavedCsv = filename; return true; };
                """)
            health_path = '**/api/health'
            page.route(health_path, lambda route: route.fulfill(status=503, content_type='application/json', body='{"error":"TEST backend unavailable"}'))
            page.goto(secure + '/addin/')
            page.wait_for_function("document.getElementById('health').textContent.indexOf('HTTP 503') !== -1")
            require(page.locator('#retryHealth').is_enabled(), 'Health error exposed and retry enabled')
            page.unroute(health_path)
            page.click('#retryHealth')
            page.wait_for_function("() => /Backend ready|Backend sẵn sàng/.test(document.getElementById('health').textContent)")
            require(page.locator('#runtime').inner_text().endswith('ES5 / XHR'), 'Runtime diagnostics')
            if legacy:
                require('Trident / IE mode 11' in page.locator('#runtime').inner_text(), 'Simulated legacy layout selected (Chromium, not IE11)')
                require(page.locator('body').evaluate("(el) => el.classList.contains('legacy-layout')"), 'Legacy layout active')
            page.select_option('#dataset', 'intel48')
            page.select_option('#voltage', 'historical')
            if not page.locator('#advanced').evaluate('(el) => el.open'):
                page.locator('#advanced summary').click()
            page.fill('#seeds', '2')
            page.fill('#pdr', '0.2')
            page.fill('#radius', '5')
            page.fill('#rounds', '8')
            with page.expect_response(lambda r: '/api/intel/experiment?' in r.url, timeout=120000) as response:
                page.click('#run')
            intel = response.value.json()
            page.wait_for_function("!document.getElementById('export').disabled", timeout=120000)
            require(len(intel['trials']) == 2 and intel['trials'][0]['rounds'] == 8, 'Browser Intel configurable run')
            require(page.locator('#trace tbody tr').count() == 8, 'Browser Intel round trace')
            for dataset, seed, g, h in [('syn5', 44053, 0, 0), ('syn7', 61000, 1, 1)]:
                page.select_option('#dataset', dataset)
                page.select_option('#mode', 'replay' if dataset == 'syn7' else 'single')
                page.locator('#greedy').set_checked(bool(g))
                page.locator('#hc').set_checked(bool(h))
                with page.expect_response(lambda r: '/api/v113/simulate?' in r.url or '/addin/replay?' in r.url, timeout=120000) as response:
                    page.click('#run')
                payload = response.value.json()
                page.wait_for_function("!document.getElementById('export').disabled", timeout=120000)
                check_snapshots(payload)
                normal = json.loads(get(plain, f'/api/v113/simulate?seed={seed}&side={dataset[-1]}&regime=aggregate_matched&traffic=surge&fault=single_relay&greedy={g}&hc={h}'))
                stripped = {k: v for k, v in payload.items() if k not in ('routing_trace', 'replay')}
                require(stripped == normal, f'{dataset}: observer changes no original metrics or decisions')
                if dataset == 'syn7':
                    require(payload['replay']['verified'] and payload['replay']['matched_metrics'] == 9, 'Browser verified 7x7 Replay')
                for i, arm in enumerate(('v69', 'v105', 'v113')):
                    page.select_option('#algo', str(i))
                    for round_no in (1, 22, 44):
                        page.locator('#routeRound').evaluate('(el, value) => {el.value = String(value);el.dispatchEvent(new Event("input",{bubbles:true}));}', round_no)
                        snapshot = payload['routing_trace'][arm][round_no - 1]
                        actual = set(svg_attributes(page, '#map [data-parent]', 'data-parent'))
                        expected = {f'{n}:{p}' for n, p in snapshot['parents'].items()}
                        require(actual == expected, f'{dataset} {arm} round {round_no}: SVG edges equal API')
                        sources = {int(value) for value in svg_attributes(page, '#map [data-role="source"]', 'data-node')}
                        require(sources == set(snapshot['awake']), f'{dataset} {arm} round {round_no}: SVG source roles equal API')
                if legacy:
                    page.click('#export')
                    require(page.evaluate("window.acoSavedCsv") == 'ACO_live_results.csv', 'Legacy CSV save API called')
                    require(page.locator('#csvText').is_visible(), 'Legacy CSV copy fallback available')
                    exported = list(csv.DictReader(page.locator('#csvText').input_value().splitlines()))
                else:
                    with page.expect_download() as download:
                        page.click('#export')
                    with open(download.value.path(), encoding='utf-8', newline='') as stream:
                        exported = list(csv.DictReader(stream))
                require(len(exported) == 3 and all(r['mean_connected_coverage_pct'] == '' and r['post_event_connected_coverage_pct'] != '' for r in exported), 'Browser CSV distinguishes Synthetic post-event coverage')
            require(not errors, f'Browser JavaScript errors ({"legacy simulation" if legacy else "normal"}): {errors}')
        finally:
            browser.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lang', required=True, choices=('VI', 'EN'))
    parser.add_argument('--browser', action='store_true')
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
        if args.browser:
            browser_check(secure, plain, context)
            browser_check(secure, plain, context, legacy=True)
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
