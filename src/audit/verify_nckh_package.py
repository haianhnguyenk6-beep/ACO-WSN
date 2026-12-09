"""Check frozen inputs, complete results, manifests and output files (stdlib only)."""
from pathlib import Path
from collections import Counter
import csv, hashlib, json, sys
import intel_lab
ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'NCKH_REPORT'
protocol = json.loads((ROOT / 'PROTOCOL_LOCK.json').read_text(encoding='utf8'))
status = intel_lab.read_status()
assert status['connectivity_ready'] and status['connectivity_records'] == 2916
assert status['connectivity_mode'] == 'bundled_quantized_measured_pdr'
assert len(intel_lab.locations()) == 54
assert sum((x['count'] for x in protocol['splits'].values())) == 96
with (OUT / 'RAW_RESULTS.csv').open(encoding='utf-8-sig') as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 2880, len(rows)
counts = Counter((r['split'] for r in rows))
assert counts == {'calibration': 480, 'validation': 960, 'holdout': 1440}, counts
ar = set((r['algorithm_key'] for r in rows))
assert ar == set(protocol['algorithms'])
assert len(set(((r['split'], r['scenario'], r['motes'], r['seed']) for r in rows))) == 576
for row in rows:
    assert 0 <= float(row['connected_coverage']) <= float(row['sensing_coverage']) <= 1
    assert 0 <= int(row['delivered_packets']) <= int(row['offered_packets']) <= int(row['potential_packets'])
    assert float(row['energy_mj']) >= 0
assert (OUT / 'BAO_CAO_NCKH_ACO_WSN_INTEL_LAB.docx').stat().st_size > 100000
assert (OUT / 'BAO_CAO_NCKH_ACO_WSN_INTEL_LAB.pdf').stat().st_size > 100000
assert (OUT / 'SLIDE_BAO_CAO_NCKH_ACO_WSN.pptx').stat().st_size > 100000
summ = json.loads((OUT / 'SUMMARY.json').read_text(encoding='utf8'))
assert summ['source_pdr_sha256'] == status['connectivity_sha256']
assert summ['protocol_sha256'] == hashlib.sha256((ROOT / 'PROTOCOL_LOCK.json').read_bytes()).hexdigest()
assert summ['script_sha256'] == hashlib.sha256((ROOT / 'paper_research.py').read_bytes()).hexdigest()
for key, val in json.loads((OUT / 'MANIFEST.json').read_text(encoding='utf8'))['checksums_sha256'].items():
    assert hashlib.sha256((OUT / key).read_bytes()).hexdigest() == val, key
print('NCKH PACKAGE VERIFIED: 576 trials, 2880 algorithm rows, 5 methods, 3 scenarios, 2 sizes, reports and original Intel PDR fingerprint')
