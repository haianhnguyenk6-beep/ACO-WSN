"""Local Windows/Linux smoke: actual HTTP API, no external service required."""
import json, threading, urllib.request, re, zipfile, csv
from html.parser import HTMLParser
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from app import Handler, ThreadingHTTPServer, ROOT
from pathlib import Path

def main():
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    base = f'http://127.0.0.1:{server.server_port}'

    def fetch(path):
        with urllib.request.urlopen(base + path, timeout=180) as r:
            assert r.status == 200
            return r.read()
    try:
        for path in ('/', '/bao-cao', '/NCKH_REPORT/BAO_CAO_3_ACO.docx', '/NCKH_REPORT/SLIDE_3_ACO.pptx', '/NCKH_REPORT/HC_SYNTHETIC_PAIRED.csv', '/NCKH_REPORT/HC_LIFETIME_PAIRED.csv'):
            assert fetch(path), path
        a = json.loads(fetch('/api/v113/simulate?seed=61000&side=7&regime=aggregate_matched&traffic=surge&fault=single_relay&hc=0'))
        b = json.loads(fetch('/api/v113/simulate?seed=61000&side=7&regime=aggregate_matched&traffic=surge&fault=single_relay&hc=1'))
        assert a['hill_climbing'] is False and b['hill_climbing'] is True
        assert a['runs']['v69']['trace'] == b['runs']['v69']['trace']
        assert len(b['runs']['v113']['trace']) == 44
        assert b['runs']['v105']['hc_moves'] > 0 and b['runs']['v113']['hc_moves'] > 0
        print('PASS HTTP synthetic 7x7 HC OFF/ON, reactive identical, 44 rounds, documents and CSV')
        from intel_lab import trial
        x = trial(44053, 48, 0.12, 4, 24, False)
        y = trial(44053, 48, 0.12, 4, 24, True)
        assert x['algorithms']['reactive_aco']['trace'] == y['algorithms']['reactive_aco']['trace']
        assert y['algorithms']['reserve_joint_aco']['hill_climbing']['moves']
        print('PASS Intel 48 motes HC OFF/ON; 24 rounds')
        arms = {'v69', 'v105', 'v113'}
        attempted = None
        faults = None
        for g, h in ((0, 0), (1, 0), (0, 1), (1, 1)):
            d = json.loads(fetch('/api/v113/simulate?seed=61000&side=7&regime=aggregate_matched&traffic=surge&fault=single_relay&greedy=' + str(g) + '&hc=' + str(h)))
            assert d['greedy'] == bool(g) and d['hill_climbing'] == bool(h) and d['factorial_mode']
            assert set(d['runs']) == arms and len(d['geometry']['nodes']) == 49
            for r in d['runs'].values():
                assert len(r['trace']) == 44
                load = [x['attempted'] for x in r['trace']]
                schedule = r['fault_events']
                if attempted is None:
                    attempted = load
                    faults = schedule
                assert load == attempted and schedule == faults
                assert 0 <= r['mean_post_connected_coverage'] <= 1
                assert r['energy_mj'] >= 0
        print('PASS synthetic 12 configurations; 44 rounds each; paired inputs')
        for count in (48, 54):
            d = json.loads(fetch('/api/intel/factorial?seed=44053&seeds=1&count=' + str(count) + '&pdr=.12&radius=4&rounds=24'))
            rows = d['rows']
            assert len(rows) == 12 and len({(r['key'], r['greedy'], r['hill_climbing']) for r in rows}) == 12
            assert {r['seed'] for r in rows} == {44053}
            assert d['rounds'] == 24 and d['count'] == count
            assert all((0 <= r['mean_connected_coverage'] <= 1 and r['total_energy_mj_model'] >= 0 for r in rows))
            print('PASS Intel', count, 'motes: 12 configurations, 24 rounds')
        links = set()

        class Links(HTMLParser):

            def handle_starttag(self, tag, attrs):
                for k, v in attrs:
                    if k in ('href', 'src') and v and v.startswith('/') and (not v.startswith('//')):
                        u = urlsplit(v)
                        links.add(u.path + ('?' + u.query if u.query else ''))
        for page in ('/', '/intel-lab', '/mo-hinh', '/aco-tung-buoc', '/phan-tich', '/kiem-chung-thuat-toan', '/bao-cao'):
            Links().feed(fetch(page).decode('utf8'))
        for link in sorted(links):
            assert fetch(link), link
        print('PASS', len(links), 'local links/assets on seven pages')
        audit_presentation(fetch)
        from io import BytesIO
        from collections import Counter
        refs = list(csv.DictReader(fetch('/NCKH_REPORT/XAC_MINH_Q1_Q2.csv').decode('utf-8-sig').splitlines()))
        assert Counter((row['sjr_quartile'] for row in refs)) == {'Q1': 7, 'Q2': 2}
        with zipfile.ZipFile(BytesIO(fetch('/NCKH_REPORT/REPRODUCTION_EVIDENCE.zip'))) as proof:
            assert proof.testzip() is None
            checks = {**json.loads(proof.read('benchmark_results.json')), **json.loads(proof.read('extra_results.json'))}
            assert len(checks) == 17 and all((r['matched_keys'] == r['expected_rows'] and r['different_rows'] == r['cell_differences'] == 0 for r in checks.values()))
            assert proof.read('XAC_MINH_Q1_Q2.csv') == fetch('/NCKH_REPORT/XAC_MINH_Q1_Q2.csv')
        print('PASS reproduction evidence archive, 17 recorded comparisons and 9 reference entries')
    finally:
        server.shutdown()
        server.server_close()
        t.join()

def audit_presentation(fetch):
    base = '/NCKH_REPORT/'
    from io import BytesIO
    ns = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main'}
    counts = []
    targets = 0
    transitions = {}
    with zipfile.ZipFile(BytesIO(fetch(base + 'SLIDE_3_ACO.pptx'))) as z:
        assert z.testzip() is None
        assert len([n for n in z.namelist() if re.fullmatch('ppt/slides/slide\\d+\\.xml', n)]) == 63
        for i in range(1, 64):
            r = ET.fromstring(z.read('ppt/slides/slide%d.xml' % i))
            t = r.find('p:timing', ns)
            tr = r.find('p:transition', ns)
            assert t is not None and tr is not None and (tr.get('advClick') == '1') and (tr.get('advTm') is None), i
            kind = list(tr)[0].tag.split('}')[-1]
            transitions[kind] = transitions.get(kind, 0) + 1
            ids = {x.get('id') for x in r.findall('.//p:spTree//p:cNvPr', ns)}
            tg = [x.get('spid') for x in t.findall('.//p:spTgt', ns)]
            assert tg and set(tg) <= ids, i
            tids = [x.get('id') for x in t.findall('.//p:cTn', ns)]
            assert len(tids) == len(set(tids)), i
            count = sum((x.get('nodeType') == 'clickEffect' for x in t.findall('.//p:cTn', ns)))
            assert 1 <= count <= 3, i
            counts.append(count)
            targets += len(tg)
    for lang, pattern in [('EN', 'Presentation control — (\\d+) click'), ('VI', 'Thao tác — bấm (\\d+) lần')]:
        script = fetch(base + 'SCRIPT_ACO_WSN_SLIDE_DEMO_' + lang + '.md').decode('utf8')
        assert list(map(int, re.findall('^## Slide (\\d+)', script, re.M))) == list(range(1, 64)), lang
        assert list(map(int, re.findall(pattern, script))) == counts, lang
    word_ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with zipfile.ZipFile(BytesIO(fetch(base + 'SCRIPT_PRESENTATION.docx'))) as z:
        assert z.testzip() is None
        root = ET.fromstring(z.read('word/document.xml'))
        paras = [''.join((t.text or '' for t in p.findall('.//w:t', word_ns))) for p in root.findall('.//w:body/w:p', word_ns)]
        headings = [int(m.group(1)) for p in paras if (m := re.match('^Slide (\\d+) — ', p))]
        assert headings == list(range(1, 64)), 'Word script slide headings'
        content = '\n'.join(paras)
        word_counts = re.findall('Presentation control — (\\d+) click|Thao tác — bấm (\\d+) lần', content)
        assert [int(x or y) for x, y in word_counts] == counts, 'Word script animation click counts'
    print('PASS Word presentation script: 63 ordered slides and matching animation clicks')
    for name, count in [('ACO_FACTORIAL_2X2.csv', 96), ('SYNTHETIC_FACTORIAL_2X2.csv', 24), ('VALIDATION_15_GATES.csv', 15), ('RAW_3_ACO.csv', 1728)]:
        rows = list(csv.DictReader(fetch(base + name).decode('utf-8-sig').splitlines()))
        assert len(rows) == count, name
    assert fetch(base + 'SLIDE_3_ACO.pdf').startswith(b'%PDF-')
    print('PASS 63 slide animation/transition definitions,', sum(counts), 'click groups,', targets, 'targets,', transitions, '; bilingual script counts and four CSV row counts')
if __name__ == '__main__':
    main()
