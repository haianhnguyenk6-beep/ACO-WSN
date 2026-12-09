"""V113 preregistered synthetic study against frozen V69 comparator.

Freeze source, code, parameters and distinct seeds before running evaluation.
No validation / holdout data are passed to the decision policy; the complete
exogenous attempt and fault schedule stay private to the simulator.

The V110 evaluator's `v110_*` field names are retained *only as an internal
metric namespace* for candidate V113; the policy is v113_simulator.CausalEfficiencyACO.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,shutil
from dataclasses import asdict
from pathlib import Path
import v110_benchmark as legacy
import v111_simulator, v112_simulator, v113_simulator
from v113_policy import V113Config
from v93_benchmark import ROOT,plan,sha,read,write

SOURCE=ROOT/'outputs_v110'
OUT=ROOT/'outputs_v113'
POLICY_FILES=('v111_policy.py','v112_policy.py','v113_policy.py','v111_simulator.py',
              'v112_simulator.py','v113_simulator.py','v113_study.py')
SOURCE_FILES=('model.json','calibration.json','calibration_risk.json')+legacy.RISK_NAMES
VALID_FILES=('protocol.json','calibration_summary.json','calibration_pairs.csv',
             'validation.json','selection.json','validation_pairs.csv')

def as_digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def study_protocol():
    base=read(SOURCE/'protocol.json')
    historical=set(base['historical_seeds'])|set(base['development_seeds'])
    historical|={c['seed'] for part in ('risk_calibration_cases','validation_cases','holdout_cases') for c in base[part]}
    # Previously explored development cases, including 440xx and 450xx.
    historical|={c['seed'] for c in plan(45000,4)}|set(range(44000,44300))
    return {'version':'V113','candidate':'causal_connected_component_spare_aco',
       'simulation':'synthetic, not real sensor hardware',
       'baseline':'v69_reactive unchanged; V105 as secondary comparator',
       'baseline_source_v110_seal':sha(SOURCE/'seal_manifest.json'),
       'policy_hashes':{name:sha(ROOT/name) for name in POLICY_FILES},
       'source_hashes':{name:sha(SOURCE/name) for name in SOURCE_FILES},
       'rounds':44,'historical_seeds':sorted(historical),'development_seeds':[],
       'risk_calibration_cases':plan(45400,3),
       'validation_cases':plan(46000,4),'holdout_cases':plan(47000,6),
       'gate':base['gate'],
       'v110_cfg':asdict(V113Config(**base['v110_cfg'])),
       'legacy_candidate_prefix':'v110',
       'note':'V113 is evaluated in the unchanged V110 15-gate logic. No retuning after validation.'}

def verify_protocol(out):
    p=read(out/'protocol.json')
    legacy.verify_seal(SOURCE)
    if sha(SOURCE/'seal_manifest.json')!=p['baseline_source_v110_seal']:raise RuntimeError('V110 baseline seal changed')
    if p['gate']!=read(SOURCE/'protocol.json')['gate']:raise RuntimeError('Validation gates changed')
    for name,h in p['policy_hashes'].items():
        if sha(ROOT/name)!=h:raise RuntimeError('Policy implementation changed: '+name)
    for name,h in p['source_hashes'].items():
        if sha(out/name)!=h or sha(SOURCE/name)!=h:raise RuntimeError('Source checkpoint changed: '+name)
    legacy.check_splits(p)
    assert len(set(c['seed'] for k in ('risk_calibration_cases','validation_cases','holdout_cases') for c in p[k]))==78
    return p

def freeze(out=OUT):
    out=Path(out)
    if out.exists():raise RuntimeError('Refuse to overwrite study output')
    legacy.verify_seal(SOURCE)
    p=study_protocol()
    legacy.check_splits(p)
    out.mkdir(parents=True)
    for n in SOURCE_FILES:shutil.copy2(SOURCE/n,out/n)
    write(out/'protocol.json',p)
    verify_protocol(out)
    print('V113 frozen: source hashes, 15 gates and 78 unique seeds',flush=True)

def run_eval(cases,p,out,stage):
    # Only legitimate input: current battery, packet prefix and observed faults.
    # The legacy evaluator checks paired traffic/fault schedules independently.
    legacy.simulate=v113_simulator.simulate
    legacy.config=lambda _:V113Config(**p['v110_cfg'])
    result_rows=[]
    model=read(out/'model.json');cal=read(out/'calibration.json');rs=legacy.source_risks(out)
    for idx,case in enumerate(cases):
        row=legacy.evaluate([case],p,model,cal,rs)['rows'][0]
        result_rows.append(row)
        if (idx+1)%4==0 or idx+1==len(cases):
            print(f'V113 {stage}: {idx+1}/{len(cases)} cases',flush=True)
    return legacy.summarize(result_rows)

def csv_rows(path,rows):
    with open(path,'w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def calibration(out=OUT):
    out=Path(out);p=verify_protocol(out)
    if (out/'calibration_summary.json').exists():raise RuntimeError('Calibration already done')
    x=run_eval(p['risk_calibration_cases'],p,out,'calibration')
    csv_rows(out/'calibration_pairs.csv',x['rows'])
    write(out/'calibration_summary.json',{k:v for k,v in x.items() if k!='rows'})
    write(out/'calibration_manifest.json',{'sha256':{n:sha(out/n) for n in ('protocol.json','calibration_pairs.csv','calibration_summary.json')}})
    print('V113 calibration complete; no parameters were fit or updated',flush=True)

def verify_calibration(out):
    p=verify_protocol(out);man=read(out/'calibration_manifest.json')
    for name,h in man['sha256'].items():
        if sha(out/name)!=h:raise RuntimeError('Calibration seal changed: '+name)
    return p

def validation(out=OUT):
    out=Path(out);p=verify_calibration(out)
    if (out/'selection.json').exists():raise RuntimeError('Validation already done')
    x=run_eval(p['validation_cases'],p,out,'validation')
    x['bootstrap']=legacy.bootstrap([r for r in x['rows'] if r['fault_count']],113020)
    csv_rows(out/'validation_pairs.csv',x['rows'])
    write(out/'validation.json',x)
    sel=legacy.select(x,p['gate'])
    sel['evaluated_version']='V113'
    sel['candidate_metric_prefix']='v110 (legacy compatibility only)'
    sel['selected_policy']=('v113_connected_spare_aco' if sel['approved'] else 'v69_reactive_reference')
    write(out/'selection.json',sel)
    names=VALID_FILES+('calibration_manifest.json',)
    write(out/'validation_seal.json',{'sha256':{n:sha(out/n) for n in names}})
    print('V113 sealed validation: %d/15 approved=%s' % (sum(sel['checks'].values()),sel['approved']),flush=True)

def verify_validation(out=OUT):
    out=Path(out);p=verify_calibration(out);s=read(out/'validation_seal.json')
    for name,h in s['sha256'].items():
        if sha(out/name)!=h:raise RuntimeError('Validation seal changed: '+name)
    old=legacy.select(read(out/'validation.json'),p['gate'])
    new=read(out/'selection.json')
    if new['checks']!=old['checks'] or new['approved']!=old['approved']:
        raise RuntimeError('Selection mismatch')
    return p

def holdout(out=OUT):
    out=Path(out);p=verify_validation(out)
    if (out/'holdout.json').exists():raise RuntimeError('Holdout already done')
    result=run_eval(p['holdout_cases'],p,out,'holdout')
    result['bootstrap']=legacy.bootstrap([r for r in result['rows'] if r['fault_count']],113021)
    result['locked_selection']=read(out/'selection.json')['selected_policy']
    result['note']='One-shot holdout after frozen validation. Never retune using this data.'
    csv_rows(out/'holdout_pairs.csv',result['rows']);write(out/'holdout.json',result)
    print('V113 holdout complete: 36 unseen topologies',flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('phase',choices=('freeze','calibration','validation','holdout','verify'))
    parser.add_argument('--out',default=str(OUT))
    a=parser.parse_args();out=Path(a.out)
    {'freeze':freeze,'calibration':calibration,'validation':validation,'holdout':holdout,
     'verify':verify_validation}[a.phase](out)
if __name__=='__main__':main()
