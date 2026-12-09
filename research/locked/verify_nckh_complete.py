"""Offline evidence and integrity checks for the NCKH deliverable."""
from __future__ import annotations
import csv,hashlib,json,zipfile
from collections import Counter
from pathlib import Path
import intel_lab
from app import check_seal_light
ROOT=Path(__file__).resolve().parent

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    original=ROOT/'NCKH_REPORT'
    manifest=json.loads((original/'MANIFEST.json').read_text())
    for rel,dig in manifest['checksums_sha256'].items():
        p=original/rel
        assert p.is_file() and sha(p)==dig,f'Original NCKH artifact changed: {rel}'
    gate=check_seal_light();selected=json.loads((ROOT/'outputs_v113/selection.json').read_text())
    assert len(selected['checks'])==15 and all(selected['checks'].values())
    assert len(intel_lab.locations())==54 and len(intel_lab.parse_connectivity())==2916
    assert len(list(csv.DictReader((original/'RAW_RESULTS.csv').open(encoding='utf-8-sig'))))==2880
    report=ROOT/'LIFETIME_REPORT'
    with (report/'LIFETIME_RAW.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    assert len(rows)==960,'Expected 960 lifetime records'
    assert Counter(r['algorithm_key'] for r in rows)=={k:192 for k in ('reactive_aco','reserve_joint_aco','efficiency_aco','dijkstra_all','greedy_dijkstra')}
    assert len({(x['split'],x['motes'],x['scenario'],x['battery_capacity_mj'],x['seed']) for x in rows})==192
    assert len({int(x['seed']) for x in rows if x['split']=='holdout'})==12
    meta=json.loads((report/'PROVENANCE.json').read_text())
    assert meta['pdr_sha256']==sha(ROOT/'data/intel_lab/connectivity.txt')
    assert meta['protocol_sha256']==sha(ROOT/'LIFETIME_PROTOCOL_LOCK.json')
    assert meta['script_sha256']==sha(ROOT/'lifetime_study.py')
    for name in ['INDEX.html','LIFETIME_SUMMARY.csv','PAIRED_CI.json','FIGURES/joint_service_nominal_48.png',
                 'FIGURES/energy_service_tradeoff.png','FIGURES/first_node_dead_48_12mj.png']:
        assert (report/name).is_file(),name
    for fname in ['BAO_CAO_NCKH_ACO_WSN_MO_RONG_TUOI_THO.docx','BAO_CAO_NCKH_ACO_WSN_MO_RONG_TUOI_THO.pdf',
                  'SLIDE_BAO_CAO_NCKH_MO_RONG.pptx']:
        assert (original/fname).is_file(),fname
    assert (original/'BAO_CAO_NCKH_ACO_WSN_MO_RONG_TUOI_THO.pdf').read_bytes().startswith(b'%PDF')
    assert zipfile.is_zipfile(original/'BAO_CAO_NCKH_ACO_WSN_MO_RONG_TUOI_THO.docx')
    assert zipfile.is_zipfile(original/'SLIDE_BAO_CAO_NCKH_MO_RONG.pptx')
    print('PASS: original manifest, 15/15 V113 seal, 2916 directed links, 2880 original rows, 960 lifetime rows, 12 holdout seeds, report and slide files')

if __name__=='__main__':main()
