"""Minimal dependency-free local dashboard server for the V113 consolidated demo.

The dashboard and saved validation/holdout data need only Python's standard library.
Interactive simulations additionally require NumPy; scientific policy code remains unmodified.
"""
from __future__ import annotations
import hashlib, json, mimetypes, sys, re
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, unquote
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'outputs_v113'
FILES = {'protocol.json', 'calibration_pairs.csv', 'calibration_summary.json', 'calibration_manifest.json', 'validation.json', 'validation_pairs.csv', 'selection.json', 'validation_seal.json', 'holdout.json', 'holdout_pairs.csv', 'RESULTS_V113.md', 'HUONG_DAN_V113.md'}
CHARTS = {'v113_validation_comparison.png', 'v113_holdout_comparison.png'}

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def check_seal_light():
    """Validate source and validation seal even without NumPy installed."""
    p = read(OUT / 'protocol.json')
    seal = read(OUT / 'validation_seal.json')
    for name, digest in seal['sha256'].items():
        if sha(OUT / name) != digest:
            raise ValueError('Validation seal changed: ' + name)
    for name, digest in p['policy_hashes'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Policy code changed: ' + name)
    for name, digest in p['source_hashes'].items():
        if sha(OUT / name) != digest or sha(ROOT / 'outputs_v110' / name) != digest:
            raise ValueError('Source checkpoint changed: ' + name)
    if sha(ROOT / 'outputs_v110' / 'seal_manifest.json') != p['baseline_source_v110_seal']:
        raise ValueError('Baseline V110 seal changed')
    selected = read(OUT / 'selection.json')
    if len(selected['checks']) != 15 or sum(selected['checks'].values()) != 15:
        raise ValueError('Expected frozen validation 15/15')
    return p

def alias(x):
    if isinstance(x, list):
        return [alias(v) for v in x]
    if isinstance(x, dict):
        out = {k: alias(v) for k, v in x.items()}
        for k, v in list(out.items()):
            if 'v110' in k:
                out[k.replace('v110', 'v113')] = v
        return out
    return x

def results():
    p = check_seal_light()
    v = read(OUT / 'validation.json')
    h = read(OUT / 'holdout.json')
    slim = lambda z: {k: x for k, x in z.items() if k != 'rows'}
    return {'protocol': {k: p[k] for k in ('version', 'candidate', 'rounds', 'gate')}, 'selection': read(OUT / 'selection.json'), 'validation': alias(slim(v)), 'holdout': alias(slim(h)), 'note': 'Synthetic only; V113 uses legacy v110 metric namespace internally.'}

def frozen_coverage_by_seed(query):
    """Expose only observed seed-level coverage from the sealed benchmark rows.

    The old V110 column namespace is the Causal Efficiency ACO candidate; this
    mapping changes labels for display, not values or original files.
    """
    split = query.get('set', ['validation'])[0]
    if split not in ('validation', 'holdout'):
        raise ValueError('Unknown benchmark split')
    check_seal_light()
    rows = read(OUT / (split + '.json'))['rows']
    arms = {'v69': 'v69', 'v105': 'v105', 'v113': 'v110'}
    result = []
    for row in rows:
        result.append({'seed': int(row['seed']), 'side': int(row['side']), 'regime': str(row['load_regime']), 'traffic': str(row['traffic']), 'fault': str(row['fault_mode']), 'sensing': {a: float(row[legacy + '_mean_post_sensing_coverage']) for a, legacy in arms.items()}, 'connected': {a: float(row[legacy + '_mean_post_connected_coverage']) for a, legacy in arms.items()}})
    return {'set': split, 'rows': result, 'source': 'Sealed benchmark data; exploratory 7x7 not included'}

def validated_query(raw, allowed=None):
    """Reject ambiguous, empty, or malformed controls rather than silently selecting OFF/default."""
    if re.search('%(?![0-9a-fA-F]{2})', raw):
        raise ValueError('Malformed percent encoding')
    q = parse_qs(raw, keep_blank_values=True, max_num_fields=24, strict_parsing=True, errors='strict')
    for key, values in q.items():
        if allowed is not None and key not in allowed:
            raise ValueError('Unknown parameter: ' + key)
        if len(values) != 1 or not values[0].strip():
            raise ValueError('Empty or repeated parameter: ' + key)
    if 'hc' in q and q['hc'][0] not in ('0', '1'):
        raise ValueError('Invalid Hill Climbing mode; use 0 or 1')
    if 'greedy' in q and q['greedy'][0] not in ('legacy', '0', '1'):
        raise ValueError('Invalid Greedy mode; use 0 or 1 (or legacy for Intel)')
    return q

def numpy_ready():
    try:
        import numpy
        return (1, 26) <= tuple(map(int, numpy.__version__.split('.')[:2])) < (3, 0)
    except (ImportError, OSError, ValueError):
        return False

def simulate_with_routes(simulator, *args, **kwargs):
    """Observe end-of-round state without changing sealed code or shared globals."""
    from types import FunctionType
    scope = dict(simulator.__globals__)
    rooted = scope['rooted_alive_nodes']
    footprint = scope['activation_footprint']
    snapshots = []

    def observe_rooted(net, tree, battery):
        result = rooted(net, tree, battery)
        snapshots.append({
            'round': len(snapshots) + 1,
            'parents': {str(n): int(p) for n, p in sorted(tree.items())},
            'alive': [n for n in range(1, len(battery)) if battery[n] > 1e-12],
            'connected': sorted(result),
        })
        return result

    def observe_footprint(masks, denom, awake, connected):
        result = footprint(masks, denom, awake, connected)
        snapshots[-1]['awake'] = sorted(awake)
        return result

    scope.update(rooted_alive_nodes=observe_rooted, activation_footprint=observe_footprint)
    observed = FunctionType(simulator.__code__, scope, simulator.__name__,
                            simulator.__defaults__, simulator.__closure__)
    observed.__kwdefaults__ = simulator.__kwdefaults__
    result = observed(*args, **kwargs)
    if len(snapshots) != len(result['trace']) or any('awake' not in row for row in snapshots):
        raise RuntimeError('Routing observer did not capture exactly one snapshot per round')
    for snapshot, row in zip(snapshots, result['trace']):
        if snapshot['round'] != row['round'] or len(snapshot['alive']) != row['alive'] or len(snapshot['awake']) != row['awake_sensors']:
            raise RuntimeError('Routing observer does not match simulator trace')
    return result, snapshots


def simulate_once(query):
    try:
        from v93_benchmark import SIZES, LOAD_REGIMES, read as sci_read
        from v92_density import fixed_area_network
        from v113_study import verify_validation
        from v113_simulator import simulate
        from v113_policy import V113Config
        from v105_benchmark import config as v105_config
        from v110_benchmark import source_risks
        from v70_stream import STREAM_SCENARIOS
        from v73_faults import FAULT_MODES
    except ImportError as e:
        raise RuntimeError('Cần cài NumPy để chạy mô phỏng: python -m pip install -r requirements.txt') from e
    verify_validation(OUT)

    def param(k, default):
        return query.get(k, [default])[0]
    seed = int(param('seed', '44053'))
    side = int(param('side', '5'))
    regime = param('regime', 'aggregate_matched')
    traffic = param('traffic', 'surge')
    fault = param('fault', 'single_relay')
    if not 0 <= seed <= 999999 or side not in (*SIZES, 7) or regime not in LOAD_REGIMES or (traffic not in STREAM_SCENARIOS) or (fault not in FAULT_MODES):
        raise ValueError('Invalid topology / traffic / fault scenario')
    p = sci_read(OUT / 'protocol.json')
    m = sci_read(OUT / 'model.json')
    c = sci_read(OUT / 'calibration.json')
    rs = source_risks(OUT)
    common = dict(conditional_calibration=rs[0], candidate_calibration=rs[1], service_gain_calibration=rs[2], multihorizon_calibration=rs[3], energy_service_calibration=rs[4], service_first_calibration=rs[5], lifetime_calibration=rs[6], side=side, load_regime=regime)
    configs = {'v69': None, 'v105': v105_config(sci_read(ROOT / 'outputs_v105/protocol.json'), sci_read(OUT / 'calibration_risk.json')), 'v113': V113Config(**p['v110_cfg'])}
    arms = {'v69': 'v69_reactive', 'v105': 'v105_joint_shadow', 'v113': 'v110_joint_shadow'}
    hc = param('hc', '0') == '1'
    greedy = param('greedy', '0') == '1'
    if 'greedy' in query and param('greedy', '0') not in ('0', '1'):
        raise ValueError('Synthetic Greedy mode must be 0 or 1')
    factorial_mode = 'greedy' in query
    if hc or greedy:
        from synthetic_hc_simulator import simulate
        common.update(greedy=greedy, hill_climbing=hc, all_arms_hc=factorial_mode)
    route_flag = param('routing_trace', '0')
    if route_flag not in ('0', '1'):
        raise ValueError('routing_trace must be 0 or 1')
    snapshots = {}
    outs = {}
    for k, arm in arms.items():
        args = (seed, traffic, fault, arm, m, c, p['rounds'], configs[k])
        if route_flag == '1':
            outs[k], snapshots[k] = simulate_with_routes(simulate, *args, **common)
        else:
            outs[k] = simulate(*args, **common)
    if len({tuple((x['attempted'] for x in z['trace'])) for z in outs.values()}) != 1:
        raise AssertionError('Unpaired offered traffic')
    if len({tuple(((x['round'], tuple(x['failed_nodes'])) for x in z['fault_events'])) for z in outs.values()}) != 1:
        raise AssertionError('Unpaired fault schedule')
    sel = sci_read(OUT / 'selection.json')
    net = fixed_area_network(seed, side)
    geometry = {'nodes': [{'id': i, 'x': round(x, 7), 'y': round(y, 7)} for i, (x, y) in enumerate(net.coords)], 'edges': [[i, j] for i, adj in net.edges.items() for j in adj if j > i], 'area_side': 4.0, 'radio_radius': 1.54}
    return {**({'routing_trace': snapshots} if snapshots else {}), 'hill_climbing': hc, 'greedy': greedy, 'factorial_mode': factorial_mode, 'geometry': geometry, 'runs': alias(outs), 'paired': True, 'deployed_policy': sel['selected_policy'], 'deployed': alias(outs['v113' if sel['approved'] else 'v69']), 'notice': 'Exploratory trial only, sealed validation and holdout unchanged.'}

class Handler(BaseHTTPRequestHandler):
    server_version = 'ACO-WSN-Research-Demo/2.0'

    def send_data(self, data, content_type='application/octet-stream', filename=None, code=200):
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if filename:
            self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
        self.end_headers()
        try:
            self.wfile.write(data)
        except (ConnectionError, BrokenPipeError):
            pass

    def send_json(self, obj, code=200):
        from english_api import localize
        self.send_data(json.dumps(localize(obj), ensure_ascii=False, allow_nan=False).encode('utf8'), 'application/json; charset=utf-8', code=code)

    def _allowed_local_host(self):
        """Only the loopback host advertised by this local demo may address it."""
        host = self.headers.get('Host', '').strip().lower()
        port = self.server.server_port
        return host in {f'127.0.0.1:{port}', f'localhost:{port}'}

    def _allowed_post_origin(self):
        """Reject cross-origin browser writes; non-browser local scripts still work."""
        origin = self.headers.get('Origin')
        port = self.server.server_port
        if origin is not None and origin not in (f'http://127.0.0.1:{port}', f'http://localhost:{port}'):
            return False
        return self.headers.get('Sec-Fetch-Site', '').lower() != 'cross-site'

    def do_POST(self):
        if not self._allowed_local_host() or not self._allowed_post_origin():
            return self.send_json({'error': 'Local dashboard only'}, 403)
        url = urlsplit(self.path)
        try:
            if url.path == '/api/intel/auto-voltage':
                from intel_voltage_auto import begin
                return self.send_json(begin())
            if url.path == '/api/intel/import-readings':
                from intel_lab import import_readings_gzip
                try:
                    size = int(self.headers.get('Content-Length', '0'))
                except ValueError:
                    raise ValueError('Không xác định được dung lượng dữ liệu')
                if size <= 0 or size > 50000000:
                    return self.send_json({'error': 'Chỉ nhận data.txt.gz tối đa 50 MB'}, 413)
                if self.headers.get('Content-Type', '').split(';')[0] not in ('application/gzip', 'application/octet-stream'):
                    raise ValueError('Định dạng truyền file không hợp lệ')
                data = self.rfile.read(size)
                if len(data) != size:
                    raise ValueError('File tải lên bị thiếu dữ liệu')
                return self.send_json(import_readings_gzip(data))
            if url.path == '/api/intel/download':
                from intel_lab import download
                kind = validated_query(url.query, {'kind'}).get('kind', ['connectivity'])[0]
                return self.send_json(download(kind))
            return self.send_json({'error': 'Unknown endpoint'}, 404)
        except (ValueError, TypeError) as e:
            return self.send_json({'error': str(e)}, 400)
        except Exception as e:
            print('Intel download error', repr(e), file=sys.stderr)
            return self.send_json({'error': 'Không tải được nguồn Intel Lab: ' + str(e)}, 503)

    def do_GET(self):
        if not self._allowed_local_host():
            return self.send_json({'error': 'Local dashboard only'}, 403)
        url = urlsplit(self.path)
        path = url.path
        try:
            if path in ('/', '/v113', '/intel-lab', '/bao-cao', '/mo-hinh', '/aco-tung-buoc', '/phan-tich', '/kiem-chung-thuat-toan'):
                page = {'/intel-lab': 'intel_lab.html', '/bao-cao': 'bao_cao.html', '/mo-hinh': 'mo_hinh.html', '/aco-tung-buoc': 'aco_tung_buoc.html', '/phan-tich': 'phan_tich.html', '/kiem-chung-thuat-toan': 'kiem_chung_thuat_toan.html'}.get(path, 'v113.html')
                return self.send_data((ROOT / 'templates' / page).read_bytes(), 'text/html; charset=utf-8')
            if path == '/README_NCKH.md':
                start = (ROOT.parents[1] / 'README_HUONG_DAN.txt').read_text(encoding='utf-8')
                original = (ROOT / 'README_NCKH.md').read_text(encoding='utf-8')
                guide = '# HƯỚNG DẪN BẢN HIỆN TẠI — ONE START FOR ALL\n\n' + start + '\n\n---\n\n# NỘI DUNG NGHIÊN CỨU GỐC (HƯỚNG DẪN LỊCH SỬ)\n\n' + original
                return self.send_data(guide.encode('utf-8'), 'text/markdown; charset=utf-8')
            if path in ('/assets/algorithm_display.js', '/assets/ux.css', '/assets/ux.js', '/assets/ux_report.css', '/assets/modern_dashboard.css', '/assets/research_ui.css', '/assets/research_steps.js', '/assets/research_comparison.js', '/assets/research_diagnostics.js', '/assets/research_diagnostics.css'):
                target = ROOT / 'assets' / Path(path).name
                return self.send_data(target.read_bytes(), 'text/css; charset=utf-8' if path.endswith('.css') else 'text/javascript; charset=utf-8')
            if any((path.startswith('/' + prefix + '/') for prefix in ('FINAL_SUBMISSION', 'NCKH_REPORT', 'LIFETIME_REPORT'))):
                decoded = unquote(path)
                pieces = decoded.strip('/').split('/')
                if len(pieces) < 2 or any((x in ('', '.', '..') or '\\' in x for x in pieces)):
                    return self.send_json({'error': 'Invalid path'}, 404)
                public = {'NCKH_REPORT/BAO_CAO_3_ACO.html', 'NCKH_REPORT/BAO_CAO_3_ACO.docx', 'NCKH_REPORT/BAO_CAO_3_ACO.pdf', 'NCKH_REPORT/SLIDE_3_ACO.pptx', 'NCKH_REPORT/RAW_3_ACO.csv', 'NCKH_REPORT/LIFETIME_RAW_3_ACO.csv', 'NCKH_REPORT/LIFETIME_SUMMARY_3_ACO.csv', 'FINAL_SUBMISSION/GIAI_THICH_KIEM_CHUNG.md', 'FINAL_SUBMISSION/GIAI_THICH_KIEM_CHUNG.html'}
                public.update(('NCKH_REPORT/FIGURES/ACO3_' + n + '.png' for n in ('ENERGY_DELIVERY', 'LIFETIME', 'COVERAGE_THEO_SEED', 'ENERGY_COVERAGE')))
                public.update(('NCKH_REPORT/' + n for n in ('SLIDE_3_ACO_57.pptx', 'SLIDE_3_ACO_57.pdf', 'SCRIPT_57.md', 'SLIDE_3_ACO.pdf', 'KICH_BAN_THUYET_TRINH_VA_PHAN_BIEN.md', 'THONG_KE_HOLDOUT_3_ACO.csv', 'CI_GHEP_CAP_3_ACO.csv', 'PHAN_TICH_THONG_KE.py', 'FIGURES/DEF_STRESS.png', 'FIGURES/DEF_LIFE.png', 'ACO_FACTORIAL_2X2.csv', 'SYNTHETIC_FACTORIAL_2X2.csv', 'PHU_LUC_DOI_CHUNG_2X2.md', 'HC_PAIRED.csv', 'HC_SUMMARY.json', 'PHU_LUC_HILL_CLIMBING.md', 'HC_SYNTHETIC_PAIRED.csv', 'HC_LIFETIME_PAIRED.csv', 'HC_EXTENSION_SUMMARY.json', 'SCRIPT_PRESENTATION.docx', 'SCRIPT_ACO_WSN_SLIDE_DEMO_EN.md', 'SCRIPT_ACO_WSN_SLIDE_DEMO_VI.md', 'INTEL_2X2_SUMMARY.csv', 'SYNTHETIC_2X2_COMPARISON.csv', 'VALIDATION_15_GATES.csv', 'DANH_MUC_CSV.csv', 'HUONG_DAN_CSV.md', 'LOCKED_RESERVE_VALIDATION_PAIRS.csv', 'LOCKED_RESERVE_HOLDOUT_PAIRS.csv', 'LOCKED_EFFICIENCY_VALIDATION_PAIRS.csv', 'LOCKED_EFFICIENCY_HOLDOUT_PAIRS.csv')))
                public.update(('NCKH_REPORT/' + n for n in ('REPRODUCTION_SUMMARY.txt', 'XAC_MINH_Q1_Q2.csv', 'REPRODUCTION_EVIDENCE.zip')))
                public.update(('LIFETIME_REPORT/' + n for n in ('INDEX.html', 'INDEX_BAI_TAP_LON.html', 'LIFETIME_RAW.csv', 'LIFETIME_SUMMARY.csv', 'PAIRED_CI.json', 'PROVENANCE.json', 'FIGURES/joint_service_nominal_48.png', 'FIGURES/energy_service_tradeoff.png', 'FIGURES/first_node_dead_48_12mj.png')))
                if '/'.join(pieces) not in public:
                    return self.send_json({'error': 'Not found'}, 404)
                base = (ROOT / pieces[0]).resolve()
                target = base.joinpath(*pieces[1:]).resolve()
                if not target.is_relative_to(base) or not target.is_file():
                    return self.send_json({'error': 'Not found'}, 404)
                if target.suffix.lower() not in ('.html', '.css', '.js', '.svg', '.png', '.jpg', '.jpeg', '.pdf', '.docx', '.pptx', '.csv', '.json', '.md', '.txt', '.webp', '.zip') and '/'.join(pieces) != 'NCKH_REPORT/PHAN_TICH_THONG_KE.py':
                    return self.send_json({'error': 'Unsupported file'}, 404)
                if target.suffix.lower() == '.md':
                    if path == '/FINAL_SUBMISSION/GIAI_THICH_KIEM_CHUNG.md' and 'text/html' in self.headers.get('Accept', '').lower() and (parse_qs(url.query).get('raw') != ['1']):
                        self.send_response(303)
                        self.send_header('Location', '/FINAL_SUBMISSION/GIAI_THICH_KIEM_CHUNG.html')
                        self.send_header('Vary', 'Accept')
                        self.send_header('Cache-Control', 'no-store')
                        self.send_header('Content-Length', '0')
                        self.end_headers()
                        return
                    return self.send_data(target.read_bytes(), 'text/plain; charset=utf-8')
                ctype = 'text/plain; charset=utf-8' if '/'.join(pieces) == 'NCKH_REPORT/PHAN_TICH_THONG_KE.py' else mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
                if target.suffix.lower() in ('.html', '.css', '.js', '.svg'):
                    ctype += '; charset=utf-8'
                return self.send_data(target.read_bytes(), ctype)
            if path == '/assets/intel_lab.js':
                return self.send_data((ROOT / 'assets/intel_lab.js').read_bytes(), 'text/javascript; charset=utf-8')
            if path == '/assets/benchmark_ui.js':
                return self.send_data((ROOT / 'assets/benchmark_ui.js').read_bytes(), 'text/javascript; charset=utf-8')
            if path == '/api/intel/layout':
                from intel_lab import locations
                coords = locations()
                return self.send_json({'nodes': [{'id': i, 'x': xy[0], 'y': xy[1]} for i, xy in sorted(coords.items())], 'note': 'Official mote coordinates only; no measured Sink position.'})
            if path == '/api/intel/status':
                from intel_lab import read_status
                return self.send_json(read_status())
            if path == '/api/intel/voltage':
                from intel_lab import voltage_daily_observations
                return self.send_json(voltage_daily_observations())
            if path == '/api/intel/auto-voltage':
                return self.send_json({'error': 'Use POST to start the voltage import'}, 405)
            if path in ('/api/intel/experiment', '/api/intel/factorial'):
                from intel_lab import trials, factorial
                q = validated_query(url.query, {'seed', 'seeds', 'count', 'pdr', 'radius', 'rounds'} | (set() if path.endswith('/factorial') else {'hc', 'greedy', 'voltage_mode'}))

                def param(k, default):
                    return q.get(k, [default])[0]
                params = dict(start=int(param('seed', '44053')), seeds=int(param('seeds', '3')), count=int(param('count', '48')), min_pdr=float(param('pdr', '.12')), radius=float(param('radius', '4.0')), rounds=int(param('rounds', '24')))
                if path.endswith('/factorial'):
                    return self.send_json(factorial(**params))
                g = param('greedy', 'legacy')
                if g not in ('legacy', '0', '1'):
                    raise ValueError('Invalid Greedy mode')
                return self.send_json(trials(**params, hill_climbing=param('hc', '0') == '1', greedy=None if g == 'legacy' else g == '1', voltage_mode=param('voltage_mode', 'auto')))
            if path == '/api/research/diagnostics':
                from validation_diagnostics import get_diagnostics
                return self.send_json(get_diagnostics())
            if path == '/api/research/design':
                from research_extension import study_design, ACO_KEYS
                d = study_design()
                d['algorithm_names'] = {k: d['algorithm_names'][k] for k in ACO_KEYS}
                d['total_rows'] = 1728
                d['source'] = 'PROTOCOL_LOCK.json + NCKH_REPORT/RAW_3_ACO.csv'
                return self.send_json(d)
            if path == '/api/research/three':
                from research_extension import three_comparison
                q = validated_query(url.query, {'split', 'scenario', 'motes'})
                param = lambda k, d: q.get(k, [d])[0]
                return self.send_json(three_comparison(split=param('split', 'holdout'), scenario=param('scenario', 'base'), motes=int(param('motes', '48'))))
            if path == '/api/research/live_three':
                from research_extension import live_three
                q = validated_query(url.query, {'seed', 'count', 'pdr', 'radius', 'hc', 'greedy'})
                param = lambda k, d: q.get(k, [d])[0]
                return self.send_json(live_three(seed=int(param('seed', '44053')), count=int(param('count', '48')), min_pdr=float(param('pdr', '0.12')), radius=float(param('radius', '4')), hill_climbing=param('hc', '0') == '1', greedy=None if param('greedy', 'legacy') == 'legacy' else param('greedy', '0') == '1'))
            if path == '/api/research/aco_steps':
                from research_extension import aco_steps
                q = validated_query(url.query, {'seed', 'count', 'pdr', 'radius', 'mode'})
                param = lambda k, d: q.get(k, [d])[0]
                return self.send_json(aco_steps(seed=int(param('seed', '44053')), count=int(param('count', '48')), min_pdr=float(param('pdr', '0.12')), mode=param('mode', 'reactive_aco'), radius=float(param('radius', '4'))))
            if path == '/api/health':
                return self.send_json({'status': 'ok', 'name': 'ACO WSN Research Demo', 'synthetic_ready': numpy_ready()})
            if path == '/api/v113/results':
                return self.send_json(results())
            if path == '/api/v113/coverage_seeds':
                return self.send_json(frozen_coverage_by_seed(validated_query(url.query, {'set'})))
            if path == '/api/v113/simulate':
                if not numpy_ready():
                    return self.send_json({'error': 'Thiếu NumPy tương thích. Đóng demo, chạy START_FOR_ALL.bat và chọn Y để cài. Intel Lab và dữ liệu đã khóa vẫn dùng được.'}, 503)
                return self.send_json(simulate_once(validated_query(url.query, {'seed', 'side', 'regime', 'traffic', 'fault', 'hc', 'greedy', 'routing_trace'})))
            if path.startswith('/api/v113/download/'):
                name = path[len('/api/v113/download/'):]
                if '/' in name or '%2f' in name.lower():
                    return self.send_json({'error': 'Invalid filename'}, 404)
                if name not in FILES:
                    return self.send_json({'error': 'File not available'}, 404)
                target = ROOT / name if name in ('RESULTS_V113.md', 'HUONG_DAN_V113.md') else OUT / name
                if not target.is_file():
                    return self.send_json({'error': 'File missing'}, 404)
                return self.send_data(target.read_bytes(), mimetypes.guess_type(name)[0] or 'application/octet-stream', name)
            if path.startswith('/api/v113/chart/'):
                name = path[len('/api/v113/chart/'):]
                if '/' in name or '%2f' in name.lower():
                    return self.send_json({'error': 'Invalid chart'}, 404)
                if name not in CHARTS:
                    return self.send_json({'error': 'Chart not available'}, 404)
                target = OUT / 'charts' / name
                if not target.is_file():
                    return self.send_json({'error': 'Chart missing'}, 404)
                return self.send_data(target.read_bytes(), 'image/png')
            return self.send_json({'error': 'Unknown endpoint'}, 404)
        except (ValueError, TypeError) as e:
            return self.send_json({'error': str(e)}, 400)
        except Exception as e:
            print('Request error:', repr(e), file=sys.stderr)
            return self.send_json({'error': str(e)}, 500)

def create_server(port=0):
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)
if __name__ == '__main__':
    http = create_server(5055)
    print(f'Open http://127.0.0.1:{http.server_port}/')
    http.serve_forever()
