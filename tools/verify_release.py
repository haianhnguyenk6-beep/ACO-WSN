import argparse
import csv
import hashlib
import importlib.util
import json
import math
import posixpath
import shutil
import statistics
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'research/evidence/reports/NCKH_REPORT'
NAMES = {'Reactive': 'Reactive ACO', 'Reserve Joint': 'Causal Reserve Joint ACO', 'Efficiency': 'Causal Efficiency ACO'}
KEYS = ('reactive_aco', 'reserve_joint_aco', 'efficiency_aco')
NS = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def number(value):
    return float(value.strip().replace(',', '.').replace('%', ''))


def close(actual, expected, tolerance=0.005001):
    require(math.isfinite(number(actual)) and abs(number(actual) - float(expected)) <= tolerance,
            f'Mismatch: slide {actual}, expected {expected}')


def table(deck, n):
    root = ET.fromstring(deck.read(f'ppt/slides/slide{n}.xml'))
    tables = root.findall('.//a:tbl', NS)
    require(len(tables) == 1, f'Slide {n}: expected one table')
    return [[''.join(t.text or '' for t in c.findall('.//a:t', NS))
             for c in r.findall('a:tc', NS)] for r in tables[0].findall('a:tr', NS)][1:]


def verify_slides(lang):
    source = ROOT / f'locales/{lang}/presentations/Presentation.pptx'
    refs = {d: {(r['ACO'], r['Greedy'], r['Hill Climbing']): r for r in rows(ROOT / f'resources/demo/{d}_saved.csv')}
            for d in ('intel48', 'intel54', 'syn5', 'syn7')}
    for d, ref in refs.items():
        require(len(ref) == 12, f'{d}: expected 12 unique configurations')
    checked = 0
    with ZipFile(source) as deck:
        names = set(deck.namelist())
        require(deck.testzip() is None, 'PowerPoint CRC failed')
        require({n for n in names if n.startswith('ppt/slides/slide') and n.endswith('.xml')} == {f'ppt/slides/slide{i}.xml' for i in range(1, 58)}, 'Expected 57 slides')
        for name in names:
            if name.endswith('.xml') or name.endswith('.rels'):
                ET.fromstring(deck.read(name))
            if name.endswith('.rels'):
                for rel in ET.fromstring(deck.read(name)):
                    if rel.attrib.get('TargetMode') == 'External':
                        continue
                    target = rel.attrib['Target']
                    base = posixpath.dirname(posixpath.dirname(name))
                    resolved = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(base, target))
                    require(resolved in names, f'Broken relationship: {name} -> {target}')
        port = 5453 if lang == 'VI' else 5454
        require(f'http://127.0.0.1:{port}/addin/' in deck.read('ppt/slides/_rels/slide41.xml.rels').decode(), 'Wrong live demo port')
        require('ppt/media/media1.mp4' in names and 'media1.mp4' in deck.read('ppt/slides/_rels/slide40.xml.rels').decode(), 'Missing embedded video')
        for n, dataset in [(45, 'intel48'), (46, 'intel48'), (47, 'intel48'), (48, 'intel48'), (51, 'intel54')]:
            body = table(deck, n)
            require(len(body) == (4 if n in (45, 46, 47) else 12), f'Slide {n}: unexpected rows')
            for r in body:
                name, mode, values = (list(NAMES.values())[n-45], r[0], r[1:]) if n in (45, 46, 47) else (NAMES[r[0]], r[1], r[2:])
                ref = refs[dataset][(name, *mode.split(' / '))]
                for value, field in zip(values, ('Energy_mJ', 'Coverage_pct', 'Demand_delivery_pct')):
                    close(value, ref[field]); checked += 1
        for r in table(deck, 52):
            for i, d in enumerate(('syn5', 'syn7')):
                ref = refs[d][(NAMES[r[0]], *r[1].split(' / '))]
                for value, field in zip(r[2:], ('Energy_mJ', 'Packets_received', 'Post_event_coverage_pct')):
                    close(value.split(' / ')[i], ref[field]); checked += 1
        raw = rows(EVIDENCE / 'RAW_3_ACO.csv')
        for j, key in enumerate(KEYS):
            group = [r for r in raw if (r['split'], r['scenario'], r['motes'], r['algorithm_key']) == ('holdout', 'base', '48', key)]
            require(len(group) == 48, 'Historical holdout must contain 48 seeds')
            for r, (field, scale, tolerance) in zip(table(deck, 44), [('connected_coverage', 100, .005001), ('delivery_per_potential', 100, .005001), ('energy_mj', 1, .005001), ('active_sensors', 1, .005001), ('energy_per_delivery_mj', 1, .00005001)]):
                close(r[j+1], statistics.mean(float(x[field]) for x in group)*scale, tolerance); checked += 1
        hc = next(r for r in rows(EVIDENCE / 'HC_PAIRED.csv') if (r['count'], r['pdr'], r['seed'], r['algorithm']) == ('48', '0.12', '44053', 'reserve_joint_aco'))
        for r, (field, tolerance) in zip(table(deck, 43), [('covered_points', .005001), ('sensing_nodes', .005001), ('awake_nodes', .005001), ('expected_energy_mj_per_round', .00005001), ('expected_delivered_per_round', .00050001)]):
            for i, prefix in enumerate(('greedy_', 'hc_')):
                close(r[i+1], hc[prefix+field], tolerance); checked += 1
        for r in table(deck, 50):
            before = refs['intel48'][(NAMES[r[0]], 'OFF', 'OFF')]
            after = refs['intel48'][(NAMES[r[0]], 'ON', 'ON')]
            close(r[1], 100*(1-float(after['Energy_mJ'])/float(before['Energy_mJ'])), .011)
            close(r[2], float(after['Coverage_pct'])-float(before['Coverage_pct']), .011)
            close(r[3], float(after['Demand_delivery_pct'])-float(before['Demand_delivery_pct']), .011)
            checked += 3
        lifetime = rows(EVIDENCE / 'LIFETIME_SUMMARY_3_ACO.csv')
        for r in table(deck, 53):
            ref = next(x for x in lifetime if x['algorithm'] == r[0] and (x['split'], x['motes'], x['scenario'], x['battery_capacity_mj']) == ('holdout', '48', 'nominal', '12.0'))
            require(ref['n_seeds'] == '12', 'Lifetime expected 12 holdout seeds')
            close(r[1], ref['first_node_dead_round_mean']); close(r[2], ref['joint_service_rounds_mean']); checked += 2
        gates = rows(EVIDENCE / 'VALIDATION_15_GATES.csv')
        require(len(gates) == 15 and sum(r['reserve_joint_aco'] == 'PASS' for r in gates) == 13 and all(r['efficiency_aco'] == 'PASS' for r in gates), 'Validation gate count mismatch')
        text54 = deck.read('ppt/slides/slide54.xml').decode()
        require('13/15' in text54 and '15/15' in text54, 'Slide 54 validation count mismatch')
    return {'language': lang, 'slides': 57, 'numeric_cells_checked': checked, 'validation_gates': {'reserve': 13, 'efficiency': 15}, 'presentation_sha256': hashlib.sha256(source.read_bytes()).hexdigest()}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_replay(lang):
    destination = ROOT / '.build' / lang / f'ACO_WSN_{lang}'
    engine = next(destination.rglob('CORE/ENGINE'))
    boot = load('release_bootstrap', engine.parent / 'bootstrap.py')
    boot.prepare_paths()
    boot.verify_fast()
    import app
    server = load('release_server', next(destination.rglob('Office_Addin/server.py')))
    result = []
    for d in ('intel48', 'intel54', 'syn5', 'syn7'):
        for g in (0, 1):
            for h in (0, 1):
                proof = server.replay(app, f'dataset={d}&greedy={g}&hc={h}')['replay']
                require(proof['verified'] and proof['matched_metrics'] == 9, f'Replay failed: {d}/{g}/{h}')
                result.append({'dataset': d, 'greedy': g, 'hc': h, 'matched_metrics': 9})
                print(f'{lang} {d} G={g} HC={h}: PASS', flush=True)
    return result


def verify_archive(lang):
    source = ROOT / f'locales/{lang}/presentations/Presentation.pptx'
    target = ROOT / 'dist' / f'ACO_WSN_{lang}.zip'
    mapping = json.loads((ROOT / 'build_map.json').read_text(encoding='utf-8'))[lang]
    with ZipFile(target) as z:
        require(z.testzip() is None, 'ZIP CRC failure')
        names = set(z.namelist())
        require(names == {f'ACO_WSN_{lang}/{n}' for n in mapping}, 'ZIP differs from declared package map')
        require(not any('Local_TLS/' in n or '/.venv' in n or n.endswith(('.key','.pem','.pfx')) for n in names), 'Private local file in ZIP')
        copies = [n for n in names if n.endswith(f'/Presentation_{lang}.pptx') or n.endswith('/SLIDE_3_ACO_57.pptx')]
        require(len(copies) == 2 and all(z.read(n) == source.read_bytes() for n in copies), 'Slides and package differ')
    slide = ROOT / 'dist' / f'Presentation_{lang}.pptx'
    shutil.copyfile(source, slide)
    return {'zip_members': len(names), 'zip_sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'slide_sha256': hashlib.sha256(slide.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lang', choices=('VI','EN'), required=True)
    parser.add_argument('--replay', action='store_true')
    parser.add_argument('--archive', action='store_true')
    args = parser.parse_args()
    result = verify_slides(args.lang)
    if args.replay:
        result['replay'] = verify_replay(args.lang)
    if args.archive:
        result.update(verify_archive(args.lang))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.archive:
        (ROOT / 'dist' / f'RELEASE_CHECK_{args.lang}.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
