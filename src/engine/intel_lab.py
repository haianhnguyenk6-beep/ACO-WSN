"""Intel Lab real-trace-informed ACO comparison (independent of sealed V113 study).

Measured: mote positions, directed aggregate packet reception probabilities (PDR),
optional per-day voltage averages. Model assumptions: sensing discs, sink's display
position, hop-level independent Bernoulli delivery, duty scheduling and energy in mJ.
This is a NEW lightweight, standalone ACO adaptation, NOT a replay of V113 models.
"""
from __future__ import annotations
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from urllib.request import Request, urlopen
import gzip, hashlib, heapq, json, math, os, random, tempfile
DATA = Path(__file__).resolve().parent / 'data' / 'intel_lab'
LINK_URL = 'https://db.csail.mit.edu/labdata/connectivity.txt'
LOG_URL = 'https://db.csail.mit.edu/labdata/data.txt.gz'
URLS = {'connectivity': ('connectivity.txt', LINK_URL, 5000000), 'readings': ('data.txt.gz', LOG_URL, 50000000)}
ALGORITHMS = ('reactive_aco', 'reserve_joint_aco', 'efficiency_aco')
NAMES = {'reactive_aco': 'Reactive ACO', 'reserve_joint_aco': 'Causal Reserve Joint ACO', 'efficiency_aco': 'Causal Efficiency ACO'}

def locations(path=None):
    positions = {}
    p = Path(path) if path is not None else DATA / 'mote_locs.txt'
    for lineno, line in enumerate(p.read_text(encoding='utf8').splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        cols = line.split()
        if len(cols) != 3:
            raise ValueError(f'Bad location record at {lineno}')
        i = int(cols[0])
        x = float(cols[1])
        y = float(cols[2])
        if i < 1 or i > 54 or i in positions or (not all(map(math.isfinite, (x, y)))):
            raise ValueError(f'Invalid mote at {lineno}')
        positions[i] = (x, y)
    if len(positions) != 54:
        raise ValueError('Expected 54 actual locations, got ' + str(len(positions)))
    return positions

def parse_connectivity(path=None, require_full=True):
    path = Path(path) if path is not None else DATA / 'connectivity.txt'
    links = {}
    lines = 0
    for lineno, line in enumerate(path.read_text(encoding='utf8').splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        parts = line.split()
        if parts == ['0', '31']:
            continue
        if len(parts) != 3:
            raise ValueError(f'Connectivity line {lineno}: expected sender receiver PDR')
        a, b = map(int, parts[:2])
        p = float(parts[2])
        lines += 1
        if not (1 <= a <= 54 and 0 <= b <= 54 and math.isfinite(p) and (0 <= p <= 1)):
            raise ValueError('Invalid directed PDR at line ' + str(lineno))
        if a == b:
            if p != 0:
                raise ValueError('Nonzero self-link PDR at line ' + str(lineno))
            continue
        if (a, b) in links:
            raise ValueError('Duplicated directed PDR')
        links[a, b] = p
    if require_full:
        expected = {(a, b) for a in range(1, 55) for b in range(55) if a != b}
        missing = expected - links.keys()
        if missing:
            raise ValueError(f'Incomplete Intel Lab PDR matrix: {len(missing)} of {len(expected)} directed links missing')
    if not links:
        raise ValueError('No PDR rows')
    return links

def read_status():
    coords = locations()
    connectivity = DATA / 'connectivity.txt'
    log = DATA / 'data.txt.gz'
    status = {'dataset': 'Intel Berkeley Research Lab (2004)', 'coordinates': len(coords), 'positions_source': 'official Intel Lab mote_locs.txt (meters)', 'connectivity_ready': False, 'readings_ready': False, 'connectivity_records': 0, 'download_url': LINK_URL, 'readings_url': LOG_URL, 'working_dir': str(DATA), 'sink_location': 'schematic_only_no_measured_coordinates', 'data_classification': 'Measured positions + measured directed PDR (offline 16-bit quantized); all benchmark outputs modeled'}
    if connectivity.is_file():
        try:
            parsed = parse_connectivity(connectivity)
            digest = hashlib.sha256(connectivity.read_bytes()).hexdigest()
            bundled_meta = DATA / 'PDR_PROVENANCE.json'
            bundle = json.loads(bundled_meta.read_text(encoding='utf8')) if bundled_meta.is_file() else {}
            is_bundled = digest == bundle.get('bundled_connectivity_sha256')
            status.update(connectivity_ready=True, connectivity_records=len(parsed), connectivity_sha256=digest, connectivity_mode='bundled_quantized_measured_pdr' if is_bundled else 'external_or_downloaded_pdr', pdr_precision_note='16-bit quantized from measured values, max abs error <0.00000763' if is_bundled else 'external file; verify provenance')
        except (ValueError, UnicodeError) as e:
            status['connectivity_error'] = str(e)
    if log.is_file():
        try:
            with gzip.open(log, 'rb') as f:
                first = f.readline(65537)
                valid = len(first) <= 65536 and bool(first.split())
            status['readings_ready'] = valid
            status['readings_bytes'] = log.stat().st_size
        except (OSError, ValueError) as e:
            status['readings_error'] = str(e)
    try:
        from intel_voltage_auto import state as voltage_auto_state
        status['voltage_auto'] = voltage_auto_state()
    except ImportError:
        pass
    return status

def voltage_lines(path, max_raw=235000000, max_line=65536):
    total = 0
    with gzip.open(path, 'rb') as stream:
        while True:
            raw = stream.readline(max_line + 1)
            if not raw:
                return
            total += len(raw)
            if len(raw) > max_line or total > max_raw:
                raise ValueError('Voltage log exceeds decompressed size or line limit')
            yield raw.decode('utf-8', errors='replace')


def validate_voltage_log(path, max_raw=235000000, minimum=1):
    valid = 0
    for line in voltage_lines(path, max_raw):
        cols = line.split()
        if len(cols) != 8 or len(cols[0]) != 10 or cols[0][4] != '-' or cols[0][7] != '-':
            continue
        try:
            mote, voltage = int(cols[3]), float(cols[7])
        except ValueError:
            continue
        if 1 <= mote <= 54 and math.isfinite(voltage) and 1.5 <= voltage <= 3.5:
            valid += 1
    if valid < minimum:
        raise ValueError('No sufficient valid Intel Lab voltage records')
    return valid


def download(kind):
    if kind not in URLS:
        raise ValueError('Unsupported Intel Lab source file')
    name, url, maxbytes = URLS[kind]
    DATA.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.intel_download_', dir=DATA)
    size = 0
    try:
        with os.fdopen(fd, 'wb') as output:
            req = Request(url, headers={'User-Agent': 'ACO-WSN-Research-Demo/1.0'})
            with urlopen(req, timeout=35) as response:
                while True:
                    chunk = response.read(262144)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > maxbytes:
                        raise ValueError('Official download larger than safety limit')
                    output.write(chunk)
        if size < 1000:
            raise ValueError('Downloaded file too small')
        if kind == 'connectivity':
            parse_connectivity(tmp)
        else:
            validate_voltage_log(tmp)
        os.replace(tmp, DATA / name)
        if kind == 'readings':
            day_voltage.cache_clear()
        return {'ok': True, 'name': name, 'size_bytes': size, 'source': url, 'sha256': hashlib.sha256((DATA / name).read_bytes()).hexdigest()}
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def import_readings_gzip(payload):
    """Import an original Intel Lab log from the user's machine, with limits.

    This only loads a real file supplied by the user; no fabricated voltage
    values are produced.  The local HTTP server accepts at most 50 MB zipped,
    and the decompressed stream is bounded to avoid accidental gzip bombs.
    """
    if not 80 <= len(payload) <= 50000000:
        raise ValueError('File data.txt.gz phải là gzip hợp lệ, dung lượng tối đa 50 MB')
    if payload[:2] != b'\x1f\x8b':
        raise ValueError('File không phải gzip; cần chọn data.txt.gz gốc')
    DATA.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.intel_import_', dir=DATA)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(payload)
        try:
            validate_voltage_log(tmp, max_raw=230000000)
        except (OSError, EOFError) as e:
            raise ValueError('File gzip bị hỏng hoặc chưa tải xong') from e
        final = DATA / 'data.txt.gz'
        os.replace(tmp, final)
        day_voltage.cache_clear()
        return {'ok': True, 'name': 'data.txt.gz', 'size_bytes': len(payload), 'measured_voltage': True, 'sha256': hashlib.sha256(payload).hexdigest()}
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

@lru_cache(maxsize=2)
def day_voltage(path, mtime_ns):
    """Read ORIGINAL voltage observations; day means are not battery-capacity estimates."""
    accum = defaultdict(lambda: [0.0, 0])
    dates = set()
    for raw in voltage_lines(path):
        chunks = raw.split()
        if len(chunks) != 8:
            continue
        day = chunks[0]
        if len(day) != 10 or day[4] != '-' or day[7] != '-':
            continue
        try:
            mote = int(chunks[3])
            volt = float(chunks[7])
        except ValueError:
            continue
        if not 1 <= mote <= 54 or not math.isfinite(volt) or (not 1.5 <= volt <= 3.5):
            continue
        key = (day, mote)
        accum[key][0] += volt
        accum[key][1] += 1
        dates.add(day)
    ordered = sorted(dates)
    by_day = {date: {mote: round(accum[date, mote][0] / accum[date, mote][1], 4) for mote in range(1, 55) if accum[date, mote][1]} for date in ordered}
    return by_day

def voltage_daily_observations():
    """Actual per-day *mean across observed motes*, not modeled energy/lifetime.

    Uses the original measured voltage rows, first averaging each mote within a
    calendar day, and only then taking an equal-weight mean over motes. This
    prevents sensors with more frequent sampling from dominating the plot.
    """
    log = DATA / 'data.txt.gz'
    if not log.is_file():
        return {'ready': False, 'days': [], 'note': 'Original Intel Lab data.txt.gz is not available'}
    daily = day_voltage(str(log.resolve()), log.stat().st_mtime_ns)
    rows = [{'date': date, 'mean_voltage_v': round(sum(by_mote.values()) / len(by_mote), 4), 'observed_motes': len(by_mote)} for date, by_mote in sorted(daily.items()) if by_mote]
    return {'ready': bool(rows), 'days': rows, 'date_count': len(rows), 'method': 'Mean of available mote daily averages (equal weight per mote)', 'note': 'Measured voltage only; not a measurement of energy (mJ) or lifetime'}

def grid_coverage(nodes, coords, disc_radius, region=None):
    """Fixed grid over bounding rectangular box; walls/obstacles not recorded."""
    if region is None:
        region = [0, 41, 0, 32]
    x0, x1, y0, y1 = region
    grid = [(x + 0.5, y + 0.5) for x in range(int(x0), int(x1)) for y in range(int(y0), int(y1))]
    rr = disc_radius * disc_radius
    masks = {i: {k for k, (x, y) in enumerate(grid) if (coords[i][0] - x) ** 2 + (coords[i][1] - y) ** 2 <= rr} for i in nodes}
    return (masks, len(grid))

def union_covered(masks, nodes):
    out = set()
    for i in nodes:
        out.update(masks[i])
    return out

def build_reverse(links, ids, min_pdr):
    incoming = defaultdict(list)
    group = set(ids)
    for (sender, receiver), prob in links.items():
        if sender in group and (receiver in group or receiver == 0) and (prob >= min_pdr):
            incoming[receiver].append((sender, prob))
    return incoming

def route_tree(incoming, mode, rng, pheromone, voltage, jitter=True):
    """Rooted shortest path tree with nonnegative costs; every parent points toward sink."""
    distances = {0: 0.0}
    parent = {}
    heap = [(0.0, 0)]
    added = set()
    while heap:
        cost, receiver = heapq.heappop(heap)
        if receiver in added or cost > distances[receiver] + 1e-10:
            continue
        added.add(receiver)
        for sender, pdr in incoming[receiver]:
            if sender in added:
                continue
            base = 0.1 - math.log(max(0.0001, pdr))
            if mode == 'reserve_joint_aco':
                base *= 1.0 + max(0.0, 2.6 - voltage.get(receiver, 2.7)) * 0.15 if receiver else 1.0
            if mode == 'efficiency_aco':
                base *= 1.0 + max(0.0, 2.7 - voltage.get(receiver, 2.7)) * 0.32 if receiver else 1.0
            tau = pheromone.get((sender, receiver), 1.0)
            weight = base * max(0.2, 1.0 + (rng.random() - 0.5) * 0.36 if jitter else 1.0) / tau ** 0.36
            attempt = cost + weight
            if attempt < distances.get(sender, float('inf')) - 1e-12:
                distances[sender] = attempt
                parent[sender] = receiver
                heapq.heappush(heap, (attempt, sender))
    return parent

def route_metric(parent, links, ids, mode, voltage):
    objective = 0.0
    for mote in ids:
        node = mote
        seen = set()
        prod = 1.0
        hops = 0
        while node in parent and node not in seen and (hops < len(ids) + 2):
            seen.add(node)
            dst = parent[node]
            p = links[node, dst]
            prod *= p
            objective += 0.11 / max(0.05, p) * (1.0 + (max(0, 2.65 - voltage.get(dst, 2.7)) * 0.06 if dst else 0.0))
            node = dst
            hops += 1
            if node == 0:
                break
        if node != 0:
            objective += 12.0
        else:
            objective += (1 - prod) * (0.6 if mode == 'reactive_aco' else 1.4)
    return objective

def optimize_routing(links, ids, min_pdr, mode, seed, voltage):
    incoming = build_reverse(links, ids, min_pdr)
    rng = random.Random(seed * 43 + {'reactive_aco': 11, 'reserve_joint_aco': 13, 'efficiency_aco': 17}[mode])
    pheromone = {(s, r): 1.0 for r, items in incoming.items() for s, p in items}
    if not pheromone:
        return ({}, 0)
    best = {}
    score = float('inf')
    ants = 9
    iters = 6
    for it in range(iters):
        best_iteration = []
        for _ in range(ants):
            candidate = route_tree(incoming, mode, rng, pheromone, voltage)
            value = route_metric(candidate, links, ids, mode, voltage)
            if value < score:
                score = value
                best = dict(candidate)
            best_iteration.append((value, candidate))
        for edge in pheromone:
            pheromone[edge] = max(0.15, pheromone[edge] * 0.83)
        if best_iteration:
            top = min(best_iteration, key=lambda z: z[0])[1]
            for node, receiver in top.items():
                pheromone[node, receiver] += 1.3
    return (best, ants * iters)

def choose_sources(mode, ids, parents, masks, volt, seed, goal=0.91, force_greedy=False):
    reachable = [n for n in ids if n in parents]
    if mode == 'reactive_aco' and (not force_greedy):
        return set(reachable)
    target = union_covered(masks, reachable)
    if not target:
        return set()
    rng = random.Random(seed * 91 + len(ids) + {'reserve_joint_aco': 17, 'efficiency_aco': 41}.get(mode, 0))
    selected = set()
    covered = set()
    while len(covered) / len(target) < goal:
        ranked = []
        for node in reachable:
            if node in selected:
                continue
            add = len(masks[node] - covered)
            if add <= 0:
                continue
            hops = 0
            u = node
            while u in parents and hops < len(ids) + 1:
                u = parents[u]
                hops += 1
                if u == 0:
                    break
            if mode in ('reactive_aco', 'reserve_joint_aco'):
                price = 1.0 + 0.06 * hops + max(0.0, 2.6 - volt.get(node, 2.7)) * 0.15
            else:
                price = 1.0 + 0.18 * hops + max(0.0, 2.8 - volt.get(node, 2.7)) * 0.36
            ratio = add / (price * len(target)) * rng.uniform(0.93, 1.07)
            ranked.append((ratio, node))
        if not ranked:
            break
        _, choice = max(ranked)
        selected.add(choice)
        covered.update(masks[choice])
    return selected

def relay_set(sources, parents):
    awake = set(sources)
    for origin in sources:
        node = origin
        seen = set()
        while node in parents and node not in seen:
            seen.add(node)
            node = parents[node]
            if node == 0:
                break
            awake.add(node)
    return awake

def expectation_of_path(node, parents, links, limit=64):
    path = []
    visited = set()
    while node and node in parents and (node not in visited) and (len(path) < limit):
        visited.add(node)
        dst = parents[node]
        pdr = links.get((node, dst))
        if pdr is None or not math.isfinite(pdr) or not 0 < pdr <= 1:
            return []
        path.append((node, dst, pdr))
        node = dst
    return path if node == 0 else []

def hill_climb_sources(sources, parents, masks, links, goal, max_steps=20, count_sink_rx=True):
    """Deterministic best-improvement local search on a fixed sink-rooted tree.

    Remove or swap one source; adding alone cannot reduce this energy objective.
    Preserve initial connected coverage, the reachable-coverage goal, and at
    least 95% of initial expected delivered packets (not a measured guarantee).
    The expectation uses exactly the simulator's independent per-hop model.
    """
    paths = {n: expectation_of_path(n, parents, links) for n in sorted(parents)}
    paths = {n: p for n, p in paths.items() if p}
    reachable = set(paths)
    initial = set(sources)
    if not initial <= reachable:
        raise ValueError('Source has no path to sink')
    bits = {n: sum((1 << i for i in masks[n])) for n in reachable}

    def cov(nodes):
        x = 0
        for n in nodes:
            x |= bits[n]
        return x.bit_count()
    txrx = {}
    delivery = {}
    awake = {}
    for n, path in paths.items():
        prob = 1.0
        cost = 0.018
        for u, v, pdr in path:
            cost += 0.11 * prob
            prob *= pdr
            if v or count_sink_rx:
                cost += 0.045 * prob
        txrx[n] = cost
        delivery[n] = prob
        awake[n] = set([n] + [v for _, v, _ in path if v])

    def metrics(nodes):
        ordered = sorted(nodes)
        rel = set()
        for n in ordered:
            rel.update(awake[n])
        return {'covered_points': cov(ordered), 'expected_energy_mj_per_round': sum((txrx[n] for n in ordered)) + 0.006 * len(rel), 'expected_delivered_per_round': sum((delivery[n] for n in ordered)), 'sensing_nodes': len(ordered), 'awake_nodes': len(rel)}
    base = metrics(initial)
    floor = max(base['covered_points'], math.ceil(goal * cov(reachable) - 1e-10))
    delivery_floor = 0.95 * base['expected_delivered_per_round']
    current = set(initial)
    before = base
    moves = []
    evaluated = 0
    for _ in range(max_steps):
        best = None
        best_score = before['expected_energy_mj_per_round']
        for remove in sorted(current):
            for add in [None] + sorted(reachable - current):
                candidate = current - {remove}
                if add is not None:
                    candidate.add(add)
                evaluated += 1
                m = metrics(candidate)
                if m['covered_points'] < floor or m['expected_delivered_per_round'] + 1e-10 < delivery_floor:
                    continue
                if m['expected_energy_mj_per_round'] < best_score - 1e-10:
                    best = (candidate, m, remove, add)
                    best_score = m['expected_energy_mj_per_round']
        if best is None:
            break
        current, before, remove, add = best
        moves.append({'remove': remove, 'add': add, 'expected_energy_mj_per_round': before['expected_energy_mj_per_round']})
    return (current, {'enabled': True, 'applied': True, 'before': base, 'after': before, 'moves': moves, 'candidates_evaluated': evaluated, 'coverage_floor_points': floor, 'delivery_floor_expected': delivery_floor, 'max_steps': max_steps})

def trial(seed=44053, count=48, min_pdr=0.12, radius=4.0, rounds=24, hill_climbing=False, greedy=None, voltage_mode="auto"):
    if voltage_mode not in ('auto', 'historical', 'measured'):
        raise ValueError('Invalid voltage mode')
    if not 0 <= int(seed) <= 999999:
        raise ValueError('Seed out of range')
    if count not in (48, 54):
        raise ValueError('Choose 48 or 54 real motes')
    if not 0.01 <= min_pdr <= 0.8:
        raise ValueError('PDR threshold must be 0.01–0.8')
    if not 2 <= radius <= 9:
        raise ValueError('Coverage radius must be 2–9 meters')
    if not 4 <= rounds <= 48:
        raise ValueError('Rounds must be 4–48')
    coords = locations()
    links = parse_connectivity()
    ids = tuple(range(1, count + 1))
    loc = {i: coords[i] for i in ids}
    masks, grid_count = grid_coverage(ids, loc, radius)
    dates = []
    voltage_by_day = {}
    log = DATA / 'data.txt.gz'
    if voltage_mode != 'historical' and log.is_file():
        voltage_by_day = day_voltage(str(log), log.stat().st_mtime_ns)
        dates = sorted(voltage_by_day)
    if voltage_mode == 'measured' and not dates:
        raise ValueError('Measured voltage unavailable')
    voltage = voltage_by_day[dates[0]] if dates else {}
    result = {}
    routed = {}
    active = {}
    relays = {}
    for mode in ALGORITHMS:
        parents, ants = optimize_routing(links, ids, min_pdr, mode, seed, voltage)
        goal = 0.87 if mode == 'efficiency_aco' else 0.96
        legacy = greedy is None
        use_greedy = mode != 'reactive_aco' if legacy else bool(greedy)
        sources = choose_sources(mode, ids, parents, masks, voltage, seed, goal=goal, force_greedy=True) if use_greedy else set(parents)
        hc = {'enabled': bool(hill_climbing), 'applied': False, 'moves': []}
        if hill_climbing and (not legacy or mode != 'reactive_aco'):
            sources, hc = hill_climb_sources(sources, parents, masks, links, goal)
        routes = {str(n): v for n, v in parents.items()}
        routed[mode] = parents
        active[mode] = sources
        relays[mode] = relay_set(sources, parents)
        sensing = len(union_covered(masks, sources)) / grid_count
        connected_sources = {n for n in sources if expectation_of_path(n, parents, links)}
        connected = len(union_covered(masks, connected_sources)) / grid_count
        result[mode] = {'name': NAMES[mode], 'sources': sorted(sources), 'relay_awake': sorted(relays[mode]), 'parent_routes': routes, 'reachable_nodes': len(parents), 'sensing_coverage': round(sensing, 5), 'connected_coverage': round(connected, 5), 'ants_evaluated': ants, 'greedy_applied': use_greedy, 'hill_climbing': hc, 'trace': []}
    for rd in range(rounds):
        observed_date = dates[min(len(dates) - 1, rd * len(dates) // rounds)] if dates else None
        avg_v = sum((voltage_by_day[observed_date][i] for i in ids if i in voltage_by_day[observed_date])) / sum((i in voltage_by_day[observed_date] for i in ids)) if observed_date and any((i in voltage_by_day[observed_date] for i in ids)) else None
        for mode in ALGORITHMS:
            sources = active[mode]
            parents = routed[mode]
            aw = relays[mode]
            modeled_energy = 0.018 * len(sources) + 0.006 * len(aw)
            delivered = 0
            for source in sorted(sources):
                for hop, (u, v, pdr) in enumerate(expectation_of_path(source, parents, links)):
                    modeled_energy += 0.11
                    draw = random.Random(seed * 1103515245 + rd * 12347 + source * 3911 + u * 131 + v * 983 + hop * 1009 & 4294967295).random()
                    if draw > pdr:
                        break
                    modeled_energy += 0.045
                    if v == 0:
                        delivered += 1
            row = {'round': rd + 1, 'date': observed_date, 'potential_demand': count, 'offered': len(sources), 'delivered': delivered, 'delivery_over_potential': round(delivered / count, 5), 'delivery_over_offered': round(delivered / max(1, len(sources)), 5), 'energy_mj_model': round(modeled_energy, 5), 'sensing_coverage': result[mode]['sensing_coverage'], 'connected_coverage': result[mode]['connected_coverage'], 'observed_mean_voltage_v': round(avg_v, 4) if avg_v is not None else None}
            result[mode]['trace'].append(row)
    for mode, r in result.items():
        r['summary'] = {'mean_sensing_coverage': round(sum((x['sensing_coverage'] for x in r['trace'])) / rounds, 5), 'mean_connected_coverage': round(sum((x['connected_coverage'] for x in r['trace'])) / rounds, 5), 'delivered_packets': sum((x['delivered'] for x in r['trace'])), 'potential_packets': count * rounds, 'total_energy_mj_model': round(sum((x['energy_mj_model'] for x in r['trace'])), 4), 'mean_delivery_over_potential': round(sum((x['delivered'] for x in r['trace'])) / (count * rounds), 5), 'awake_nodes': len(r['relay_awake']), 'sensing_nodes': len(r['sources'])}
    sink_x = sum((x for x, y in loc.values())) / len(loc)
    sink_y = sum((y for x, y in loc.values())) / len(loc)
    provenance = read_status()
    return {'seed': seed, 'nodes': [{'id': i, 'x': coords[i][0], 'y': coords[i][1]} for i in ids], 'sink_display': {'id': 0, 'x': round(sink_x, 4), 'y': round(sink_y, 4), 'note': 'schematic_only'}, 'source': 'Intel Lab observed positions and directed, time-averaged PDR (2004)', 'dataset': {'mote_count': count, 'mode': '48 motes + schematic sink (logical 7×7)' if count == 48 else '54 actual motes + schematic sink', 'connectivity_sha256': hashlib.sha256((DATA / 'connectivity.txt').read_bytes()).hexdigest(), 'connectivity_mode': provenance.get('connectivity_mode', 'external_or_downloaded_pdr'), 'pdr_precision_note': provenance.get('pdr_precision_note', ''), 'voltage_loaded': bool(dates), 'voltage_mode': 'measured' if dates else 'historical', 'requested_voltage_mode': voltage_mode, 'measured_voltage_dates': len(dates), 'selected_ids': '1..' + str(count), 'pdr_threshold': min_pdr, 'sensing_radius_m': radius, 'sensing_area': '41m × 32m bounding rectangle; unobstructed disks, not measured'}, 'rounds': rounds, 'paired_random_draws': True, 'greedy': greedy, 'experiment_mode': mode_label(greedy, hill_climbing), 'hill_climbing': bool(hill_climbing), 'algorithms': result, 'warnings': ['Packet delivery is Monte-Carlo sampled from measured long-term PDR, not packet logs.', 'mJ and sensing/connected coverage are modeled, NOT measured Intel Lab outcomes.', 'Algorithm variants are NEW simplified ACO adaptations, not sealed synthetic-study V113 policies.', 'Sink display position is schematic; connectivity to receiver 0 is measured PDR.', 'Bundled offline PDR is 16-bit quantized measured data; max absolute precision loss < 0.00000763.', 'Original voltage readings are bundled offline; the plotted daily voltage is measured, while coverage, packet delivery and energy (mJ) are modeled.', 'No dataset is added to or used to refit the original sealed validation/holdout.']}

def trials(start=44053, seeds=3, count=48, min_pdr=0.12, radius=4.0, rounds=24, hill_climbing=False, greedy=None, voltage_mode="auto"):
    if not 1 <= seeds <= 8 or not 0 <= start <= 999999 - seeds + 1:
        raise ValueError('Use 1–8 seeds in range')
    experiments = [trial(start + i, count, min_pdr, radius, rounds, hill_climbing, greedy, voltage_mode) for i in range(seeds)]
    byseed = [{'seed': x['seed'], **{name: dict(x['algorithms'][name]['summary']) for name in ALGORITHMS}} for x in experiments]
    return {'trials': experiments, 'by_seed': byseed, 'algorithm_names': NAMES, 'greedy': greedy, 'experiment_mode': mode_label(greedy, hill_climbing), 'hill_climbing': bool(hill_climbing), 'warning': 'Observed Intel positions + aggregate directed PDR; all outcomes are new modeled experiments.'}

def mode_label(greedy, hill_climbing):
    if greedy is None:
        return 'Original policies' + (' + legacy HC' if hill_climbing else '')
    return 'ACO' + (' + Greedy' if greedy else '') + (' + Hill Climbing' if hill_climbing else '')

def factorial(start=44053, seeds=3, count=48, min_pdr=0.12, radius=4.0, rounds=24):
    """Independent 2x2 ablation; each arm shares inputs and paired random draws."""
    rows = []
    for greedy, hc in ((False, False), (True, False), (False, True), (True, True)):
        batch = trials(start, seeds, count, min_pdr, radius, rounds, hc, greedy)
        for exp in batch['trials']:
            for key in ALGORITHMS:
                a = exp['algorithms'][key]
                rows.append({'seed': exp['seed'], 'algorithm': NAMES[key], 'key': key, 'greedy': greedy, 'hill_climbing': hc, 'mode': mode_label(greedy, hc), 'hc_moves': len(a['hill_climbing']['moves']), **a['summary']})
    return {'rows': rows, 'count': count, 'seeds': seeds, 'rounds': rounds, 'pdr': min_pdr, 'radius': radius, 'warning': 'Exploratory Intel 2x2 ablation only; original policy and sealed synthetic validation remain unchanged.'}
