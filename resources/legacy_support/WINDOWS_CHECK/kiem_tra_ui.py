"""Real browser UI checks on the user's Windows machine. No mock routes, no policy bypass."""
import sys, os, threading, csv, tempfile, traceback, site, hashlib, pathlib
from pathlib import Path
from urllib.parse import urlparse
ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent
if (HERE / '.qa_tools').is_dir():
    site.addsitedir(str(HERE / '.qa_tools'))
from playwright.sync_api import sync_playwright, expect
expect.set_options(timeout=180000)
engine = ROOT / 'CORE' / 'ENGINE'
sys.path[:0] = [str(ROOT / 'CORE'), str(engine)]
import bootstrap
bootstrap.prepare_paths()
os.chdir(engine)
from app import create_server, check_seal_light
check_seal_light()
server = create_server(0)
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{server.server_port}'
fail = []
errors = []
bad_http = []

def run(label, fn):
    try:
        fn()
        print('PASS', label, flush=True)
    except Exception as exc:
        fail.append(label)
        print('FAIL', label, repr(exc), flush=True)

def main():
    with sync_playwright() as p:
        browser = None
        for channel in ('msedge', 'chrome'):
            try:
                browser = p.chromium.launch(channel=channel, headless=False)
                break
            except Exception as exc:
                print('Browser unavailable:', channel, repr(exc), flush=True)
        if browser is None:
            raise RuntimeError('Installed Edge or Chrome is required; no policy changes attempted.')
        ctx = browser.new_context(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
        page = ctx.new_page()
        page.set_default_timeout(180000)
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('response', lambda r: bad_http.append((r.status, r.url)) if r.url.startswith(base) and r.status >= 400 and (urlparse(r.url).path != '/favicon.ico') else None)

        def goto(path):
            res = page.goto(base + path, wait_until='load', timeout=30000)
            assert res and res.ok
            expect(page.locator('#main-content')).to_be_visible(timeout=30000)
        try:
            goto('/')

            def nav():
                for path in ['/intel-lab', '/mo-hinh', '/aco-tung-buoc', '/phan-tich', '/kiem-chung-thuat-toan', '/bao-cao', '/']:
                    page.locator('.ux-navigation a[href="' + path + '"]').first.click()
                    page.wait_for_url(base + path)
                    expect(page.locator('#main-content')).to_be_visible()
            run('Seven pages via real sidebar links', nav)

            def synthetic():
                goto('/')
                page.locator('#side').select_option('7')
                page.locator('#seed').fill('61000')
                page.locator('#run-factorial').click()
                expect(page.locator('#run-factorial')).to_be_enabled()
                expect(page.locator('#synthetic-factorial-results')).to_be_visible()
                expect(page.locator('#synthetic-factorial-results tbody tr')).to_have_count(12)
                with tempfile.TemporaryDirectory() as td:
                    with page.expect_download() as info:
                        page.locator('#synthetic-factorial-csv').click()
                    out = Path(td) / 'synthetic.csv'
                    info.value.save_as(out)
                    with out.open(encoding='utf-8-sig', newline='') as f:
                        rows = list(csv.DictReader(f))
                    assert len(rows) == 12 and len({(r['algorithm'], r['greedy'], r['hill_climbing']) for r in rows}) == 12
                    assert all((int(r['seed']) == 61000 and int(r['side']) == 7 and (int(r['rounds']) == 44) and r['baseline_energy_mj'] for r in rows))
                page.locator('#synthetic-greedy').select_option('1')
                page.locator('#synthetic-hc').select_option('1')
                page.locator('#run').click()
                expect(page.locator('#run')).to_be_enabled()
                expect(page.locator('#live-charts')).to_be_visible()
            run('Synthetic 7x7, 12 configurations and single-run charts', synthetic)

            def intel(count):
                goto('/intel-lab')
                page.locator('#intel-count').select_option(str(count))
                page.locator('#intel-seeds').select_option('1')
                page.locator('#intel-seed').fill('44053')
                page.locator('#intel-factorial').click()
                expect(page.locator('#intel-factorial')).to_be_enabled()
                expect(page.locator('#intel-factorial-output')).to_be_visible()
                expect(page.locator('#intel-factorial-table tbody tr')).to_have_count(12)
                with tempfile.TemporaryDirectory() as td:
                    with page.expect_download() as info:
                        page.locator('#intel-factorial-csv').click()
                    out = Path(td) / 'data.csv'
                    info.value.save_as(out)
                    with out.open(encoding='utf-8-sig') as f:
                        rows = list(csv.DictReader(f))
                    assert len(rows) == 12 and len({(r['key'], r['greedy'], r['hill_climbing']) for r in rows}) == 12
                    assert all((int(r['seed']) == 44053 for r in rows))
            for c in (48, 54):
                run('Intel ' + str(c) + ' motes: 12 configurations + actual CSV download', lambda c=c: intel(c))

            def analysis():
                goto('/phan-tich')
                page.locator('#live3-factorial').click()
                expect(page.locator('#live3-factorial')).to_be_enabled()
                expect(page.locator('#live3-factorial-results')).to_be_visible()
                expect(page.locator('#live3-factorial-results tbody tr')).to_have_count(12)
            run('Three-ACO Analysis: actual 12-mode button', analysis)

            def steps():
                goto('/aco-tung-buoc')
                page.locator('#step-algorithm').select_option('efficiency_aco')
                page.locator('#step-run').click()
                expect(page.locator('#step-results')).to_be_visible()
                expect(page.locator('#step-counter')).to_have_text('1 / 6')
                for _ in range(5):
                    page.locator('#step-next').click()
                expect(page.locator('#step-counter')).to_have_text('6 / 6')
            run('ACO Step-by-Step 1 to 6', steps)

            def diag():
                goto('/kiem-chung-thuat-toan')
                expect(page.locator('#diag-switch button')).to_have_count(3)
                expect(page.locator('#diag-matrix tbody tr')).to_have_count(15)
                for id in ('v69', 'v105', 'v113'):
                    page.locator('#diag-switch button[data-id="' + id + '"]').click()
                    expect(page.locator('#diag-switch button[data-id="' + id + '"]').first).to_have_attribute('aria-pressed', 'true')
                    expect(page.locator('#diag-matrix [data-record-id="' + id + '"].active-col')).to_have_count(16)
            run('Validation tabs, baseline and all 15 gates', diag)

            def report_downloads():
                goto('/bao-cao')
                page.locator('#report-docs summary').click()
                for n in ('SLIDE_3_ACO.pptx', 'SCRIPT_PRESENTATION.docx'):
                    with tempfile.TemporaryDirectory() as td:
                        with page.expect_download() as info:
                            page.locator('#report-docs a[href="/NCKH_REPORT/' + n + '"]').click()
                        out = Path(td) / n
                        info.value.save_as(out)
                        assert hashlib.sha256(out.read_bytes()).digest() == hashlib.sha256((engine / 'NCKH_REPORT' / n).read_bytes()).digest()
            run('Reports: actual PPTX and DOCX downloads', report_downloads)

            def layout():
                for width, height in [(1440, 900), (390, 844)]:
                    page.set_viewport_size({'width': width, 'height': height})
                    for path in ['/', '/intel-lab', '/mo-hinh', '/aco-tung-buoc', '/phan-tich', '/kiem-chung-thuat-toan', '/bao-cao']:
                        goto(path)
                        page.wait_for_timeout(500)
                        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 3'), f'{width}px: {path}: horizontal overflow'
                page.set_viewport_size({'width': 1440, 'height': 900})
                goto('/')
                page.locator('#ux-present').click()
                expect(page.locator('body')).to_have_class(__import__('re').compile('\\bpresenting\\b'))
                page.keyboard.press('Escape')
                expect(page.locator('body')).not_to_have_class(__import__('re').compile('\\bpresenting\\b'))
            run('Desktop/mobile layout and presentation mode toggle', layout)
        finally:
            ctx.close()
            browser.close()
try:
    main()
    print('JavaScript page errors:', errors)
    print('Local HTTP errors:', bad_http)
    if fail or errors or bad_http:
        sys.exit(1)
    print('PASS all browser UI checks. Visual inspection is still recommended.')
except Exception:
    traceback.print_exc()
    sys.exit(2)
finally:
    server.shutdown()
    server.server_close()
