"""V110 pre-registered synthetic paired study; no policy tuning on holdout.

Phase sequence: freeze -> calibration -> validation -> sealed decision -> holdout.
Rejects overwrites, checks V105 immutable source and code hashes at every phase.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,statistics,shutil
from pathlib import Path
from dataclasses import asdict
import numpy as np
from v93_benchmark import ROOT,read,write,sha,plan,SIZES,LOAD_REGIMES
from v105_benchmark import (RISK_NAMES,METRICS,source_risks,verify_seal as verify_v105,
                            check_splits as check_v105_splits,config as v105_config)
from v110_simulator import simulate
from v110_policy import V110Config
from v70_stream import STREAM_SCENARIOS
from v73_faults import FAULT_MODES
SOURCE=ROOT/'outputs_v105'
OUT=ROOT/'outputs_v110'
POLICY_FILES=('v106_diagnostics.py','v107_explorer.py','v108_stress_guard.py','v109_duty.py',
              'v110_policy.py','v110_simulator.py','v110_benchmark.py')
ARMS={'v69':'v69_reactive','v105':'v105_joint_shadow','v110':'v110_joint_shadow'}
METRICS110=METRICS+('v110_attempts','v110_valid','v110_safe','v110_accepted','v110_feedback_wakes')
CHECKPOINT=('protocol.json','model.json','calibration.json','calibration_risk.json')+RISK_NAMES
CALIB=CHECKPOINT+('calibration_pairs.csv','calibration_summary.json')
SEALED=CALIB+('calibration_manifest.json','validation.json','selection.json')


def protocol():
    v105=read(SOURCE/'protocol.json')
    hist=sorted(set(v105['historical_seeds']+v105['development_seeds']+
        [c['seed'] for k in ('risk_calibration_cases','validation_cases','holdout_cases') for c in v105[k]]))
    return {'version':'V110','title':'Causal Audited ACO + Stress Shield + Feedback Recovery',
       'baseline':'V69 frozen (real routing) and V105 shadow',
       'source_v105_seal_sha256':sha(SOURCE/'seal_manifest.json'),
       'historical_seeds':hist,'development_seeds':list(range(42000,42009)),
       'risk_calibration_cases':plan(42500,3),'validation_cases':plan(42800,4),
       'holdout_cases':plan(43200,6),'rounds':44,'sides':list(SIZES),
       'load_regimes':list(LOAD_REGIMES),'v110_cfg':asdict(V110Config(**vars(v105_config(v105,read(SOURCE/'calibration_risk.json'))))),
       'gate':v105['gate'], 'policy_sha256':{name:sha(ROOT/name) for name in POLICY_FILES},
       'experimental_note':'Synthetic paired fault/traffic schedules; hidden offered demand remains unmet when sleeping. No external-world certification.'}


def check_splits(p):
    return check_v105_splits({k:p[k] for k in ('historical_seeds','development_seeds','risk_calibration_cases','validation_cases','holdout_cases')})


def verify_source_and_policy(p):
    verify_v105(SOURCE)
    if p['source_v105_seal_sha256']!=sha(SOURCE/'seal_manifest.json'):raise ValueError('V105 source seal changed')
    for name,h in p['policy_sha256'].items():
        if sha(ROOT/name)!=h:raise ValueError('Policy implementation changed: '+name)


def config(p):return V110Config(**p['v110_cfg'])


def simulate_case(case,arm,p,m,c,rs):
    seed=case['seed'];i=seed%20
    traffic=STREAM_SCENARIOS[i%len(STREAM_SCENARIOS)]
    fault=FAULT_MODES[i%len(FAULT_MODES)]
    candidate_cfg=(config(p) if arm=='v110_joint_shadow' else
                   v105_config(read(SOURCE/'protocol.json'),read(SOURCE/'calibration_risk.json')) if arm=='v105_joint_shadow' else None)
    return simulate(seed,traffic,fault,arm,m,c,p['rounds'],candidate_cfg,
        conditional_calibration=rs[0],candidate_calibration=rs[1],
        service_gain_calibration=rs[2],multihorizon_calibration=rs[3],
        energy_service_calibration=rs[4],service_first_calibration=rs[5],
        lifetime_calibration=rs[6],side=case['side'],load_regime=case['load_regime'])


def evaluate(cases,p,m,c,rs):
    rows=[]
    for case in cases:
        outs={k:simulate_case(case,arm,p,m,c,rs) for k,arm in ARMS.items()}
        offered=[tuple(row['attempted'] for row in z['trace']) for z in outs.values()]
        faults=[tuple((e['round'],tuple(e['failed_nodes'])) for e in z['fault_events']) for z in outs.values()]
        if not all(x==offered[0] for x in offered):raise AssertionError('Unpaired packet offers')
        if not all(x==faults[0] for x in faults):raise AssertionError('Unpaired failures')
        for key,z in outs.items():
            if z['accepted_rounds']!=sum(d['accepted'] for d in z['decisions']):raise AssertionError('Phantom accepted routes')
            if z['changed_parent_nodes']!=sum(d['changed_nodes_vs_v69'] for d in z['decisions']):raise AssertionError('Phantom parent changes')
        row={'seed':case['seed'],'side':case['side'],'nodes':case['side']**2,
             'load_regime':case['load_regime'],'fault_count':outs['v69']['fault_count'],
             'traffic':outs['v69']['traffic'],'fault_mode':outs['v69']['fault_mode']}
        for label,z in outs.items():
            for metric in METRICS110:row[f'{label}_{metric}']=z[metric]
            row[f'{label}_accepted_rounds']=z['accepted_rounds']
            row[f'{label}_changed_parent_nodes']=z['changed_parent_nodes']
        rows.append(row)
    return summarize(rows)

def summarize(rows):
    faulty=[r for r in rows if r['fault_count']>0]
    def group(group_rows):
        z={'count':len(group_rows),'route_changes':sum(r['v110_accepted_rounds'] for r in group_rows),
           'aco_local_admissions':sum(r['v110_v110_accepted'] for r in group_rows),
           'local_candidates_evaluated':sum(r['v110_v110_attempts'] for r in group_rows),
           'sleep_rounds':sum(r['v110_sleep_sensor_rounds'] for r in group_rows),
           'sleep_topologies':sum(r['v110_sleep_sensor_rounds']>0 for r in group_rows)}
        for metric in METRICS110:
            for arm in ARMS:
                z[f'avg_{arm}_{metric}']=round(statistics.mean(r[f'{arm}_{metric}'] for r in group_rows),7) if group_rows else 0.
        for label,metric in (('delivery','post_delivered'),('joint','post_joint_service_coverage_75'),('coverage','mean_post_connected_coverage')):
            z[label+'_nondegrade']=sum(r[f'v110_{metric}']>=r[f'v69_{metric}']-1e-7 for r in group_rows)
        z['offered_suppression_fraction']=round(sum(r['v110_post_withheld_offered_packets'] for r in group_rows)/max(1,sum(r['v69_post_attempted'] for r in group_rows)),7)
        return z
    return {'topologies':len(rows),'fault_topologies':len(faulty),
         'true_route_changes':sum(r['v110_accepted_rounds'] for r in rows),
         'local_aco_admissions':sum(r['v110_v110_accepted'] for r in rows),
         'local_candidates_evaluated':sum(r['v110_v110_attempts'] for r in rows),
         'sensor_sleep_rounds':sum(r['v110_sleep_sensor_rounds'] for r in rows),
         'sleep_topologies':sum(r['v110_sleep_sensor_rounds']>0 for r in rows),
         'early_wake_rounds':sum(r['v110_v96_early_wake_rounds'] for r in rows),
         'wake_interventions':sum(r['v110_v95_wake_interventions'] for r in rows),
         'fault_summary':group(faulty),
         'strata':{str(side):group([r for r in faulty if r['side']==side]) for side in SIZES},
         'cells':{f'{side}_{regime}':group([r for r in faulty if r['side']==side and r['load_regime']==regime]) for side in SIZES for regime in LOAD_REGIMES},
         'rows':rows}


def bootstrap(rows,seed=110099,draws=2500):
    if not rows:return {}
    rng=np.random.default_rng(seed);inds=rng.integers(0,len(rows),(draws,len(rows)))
    out={}
    for metric in ('post_delivered','post_mj_packet','post_energy_mj','post_service_rounds_75',
                   'mean_post_connected_coverage','post_joint_service_coverage_75','post_withheld_offered_packets'):
        for arm in ('v105','v110'):
            diff=np.array([r[f'{arm}_{metric}']-r[f'v69_{metric}'] for r in rows],dtype=float)
            means=diff[inds].mean(axis=1)
            out[f'{arm}_minus_v69_{metric}']={'mean':round(float(diff.mean()),7),
                  'ci95':[round(float(np.quantile(means,q)),7) for q in (.025,.975)]}
    return out


def select(val,gate):
    f=val['fault_summary'];n=f['count']
    delta=lambda k:f[f'avg_v110_{k}']-f[f'avg_v69_{k}']
    ratio=lambda k:f[f'avg_v110_{k}']/max(1e-12,f[f'avg_v69_{k}'])
    checks={
       'real_joint_route_updates':val['true_route_changes']>=gate['min_actual_route_changes'],
       'observed_feedback_wakes':val['wake_interventions']>=gate['min_wake_interventions'],
       'early_reactivation':val['early_wake_rounds']>=gate['min_early_wake_rounds'],
       'nontrivial_activation':val['sensor_sleep_rounds']>=gate['min_sleep_sensor_rounds'] and val['sleep_topologies']>=gate['min_nontrivial_sleep_topologies'],
       'paired_delivery':f['delivery_nondegrade']>=n*gate['min_paired_delivered_nonloss'],
       'paired_joint_service':f['joint_nondegrade']>=n*gate['min_paired_joint_service_nonloss'],
       'paired_connected_coverage':f['coverage_nondegrade']>=n*gate['min_paired_connected_coverage_nonloss'],
       'coverage_each_cell':all(x['coverage_nondegrade']>=x['count']*gate['min_per_cell_coverage_fraction'] for x in val['cells'].values()),
       'mean_connected_coverage':delta('mean_post_connected_coverage')>=-gate['max_mean_connected_coverage_loss'],
       'mean_delivered':delta('post_delivered')>=gate['min_mean_delivered_gain'],
       'joint_service':delta('post_joint_service_coverage_75')>=gate['min_mean_joint_service_gain'],
       'mean_service75':delta('post_service_rounds_75')>=gate['min_mean_service75_gain'],
       'energy_per_packet':ratio('post_mj_packet')<=gate['max_post_energy_per_packet_ratio'],
       'total_energy':ratio('post_energy_mj')<=gate['max_mean_post_total_energy_ratio'],
       'offered_suppression':f['offered_suppression_fraction']<=gate['max_mean_suppression_fraction']}
    approved=all(checks.values())
    return {'approved':approved,'checks':checks,
       'selected_policy':'v110_guarded_aco_joint_shadow' if approved else 'v69_all_awake_reference_cross_density',
       'stage':'Locked before holdout','note':'Gate unchanged from V105. Holdout never affects selected policy. Synthetic only.'}


def _write_csv(path,rows):
    with Path(path).open('w',newline='',encoding='utf8') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)


def verify_checkpoint(out):
    out=Path(out);p=read(out/'protocol.json');check_splits(p)
    verify_source_and_policy(p)
    for name in CHECKPOINT[1:]:
        if p['frozen_sha256'][name]!=sha(out/name):raise ValueError('Checkpoint modified: '+name)
    return True


def verify_calibration(out):
    out=Path(out);verify_checkpoint(out)
    manifest=read(out/'calibration_manifest.json')
    for name in CALIB:
        if manifest['sha256'][name]!=sha(out/name):raise ValueError('Calibration modified: '+name)
    return True


def verify_seal(out=OUT):
    out=Path(out);d=read(out/'seal_manifest.json')
    if d.get('version')!='V110' or set(d['sha256'])!=set(SEALED):raise ValueError('Bad seal')
    for name in SEALED:
        if d['sha256'][name]!=sha(out/name):raise ValueError('Seal changed: '+name)
    return verify_calibration(out)


def freeze(out):
    out=Path(out)
    if out.exists():raise RuntimeError('Refusing to overwrite destination')
    p=protocol();check_splits(p);verify_source_and_policy(p)
    out.mkdir(parents=True)
    p['frozen_sha256']={}
    for name in CHECKPOINT[1:]:
        source=(SOURCE/name) if (SOURCE/name).is_file() else None
        if source is None:raise ValueError('Missing original checkpoint '+name)
        shutil.copy2(source,out/name)
        p['frozen_sha256'][name]=sha(out/name)
    write(out/'protocol.json',p)
    print('V110 frozen',flush=True)


def calibrate(out):
    out=Path(out)
    if (out/'calibration_manifest.json').exists():raise RuntimeError('Calibration already frozen')
    verify_checkpoint(out);p=read(out/'protocol.json')
    result=evaluate(p['risk_calibration_cases'],p,read(out/'model.json'),read(out/'calibration.json'),source_risks(out))
    _write_csv(out/'calibration_pairs.csv',result['rows'])
    write(out/'calibration_summary.json',{k:v for k,v in result.items() if k!='rows'})
    write(out/'calibration_manifest.json',{'version':'V110','sha256':{name:sha(out/name) for name in CALIB}})
    print('V110 calibrated',result['topologies'],flush=True)


def validate(out):
    out=Path(out)
    if (out/'validation.json').exists():raise RuntimeError('Validation exists')
    verify_calibration(out);p=read(out/'protocol.json')
    result=evaluate(p['validation_cases'],p,read(out/'model.json'),read(out/'calibration.json'),source_risks(out))
    result['bootstrap']=bootstrap([r for r in result['rows'] if r['fault_count']>0],110020)
    write(out/'validation.json',result)
    write(out/'selection.json',select(result,p['gate']))
    write(out/'seal_manifest.json',{'version':'V110','sha256':{name:sha(out/name) for name in SEALED}})
    _write_csv(out/'validation_pairs.csv',result['rows'])
    print('V110 validation',sum(read(out/'selection.json')['checks'].values()),'/15',flush=True)


def holdout(out):
    out=Path(out)
    if (out/'holdout.json').exists():raise RuntimeError('Holdout exists')
    verify_seal(out);p=read(out/'protocol.json')
    result=evaluate(p['holdout_cases'],p,read(out/'model.json'),read(out/'calibration.json'),source_risks(out))
    result['bootstrap']=bootstrap([r for r in result['rows'] if r['fault_count']>0],110021)
    result['deployed_policy']=read(out/'selection.json')['selected_policy']
    result['note']='Independent holdout with policy locked at validation. Do not retune on these results.'
    write(out/'holdout.json',result)
    _write_csv(out/'holdout_pairs.csv',result['rows'])
    print('V110 holdout',result['topologies'],flush=True)


def batch(out,stage,start,count):
    out=Path(out)
    if stage not in ('calibration','validation','holdout'):raise ValueError('Bad stage')
    if stage=='calibration':verify_checkpoint(out)
    elif stage=='validation':verify_calibration(out)
    else:verify_seal(out)
    p=read(out/'protocol.json');name={'calibration':'risk_calibration_cases',
         'validation':'validation_cases','holdout':'holdout_cases'}[stage]
    cases=p[name]
    if start<0 or count<1 or start>=len(cases):raise ValueError('Invalid batch range')
    portion=cases[start:start+count]
    result=evaluate(portion,p,read(out/'model.json'),read(out/'calibration.json'),source_risks(out))
    fn=out/f'batch_{stage}_{start:03}.json'
    if fn.exists():raise RuntimeError('Batch already written')
    write(fn,{'stage':stage,'start':start,'count':len(portion),'rows':result['rows'],
              'requested_seeds':[x['seed'] for x in portion]})
    print('Completed',stage,start,len(portion),flush=True)

def assemble(out,stage):
    out=Path(out)
    p=read(out/'protocol.json')
    name={'calibration':'risk_calibration_cases','validation':'validation_cases','holdout':'holdout_cases'}[stage]
    plan_cases=p[name]
    files=sorted(out.glob(f'batch_{stage}_*.json'))
    rows={}
    for fn in files:
        chunk=read(fn)
        if chunk['stage']!=stage:raise ValueError('Mismatched chunk')
        expected=plan_cases[chunk['start']:chunk['start']+chunk['count']]
        if chunk['requested_seeds']!=[x['seed'] for x in expected]:raise ValueError('Chunk seeds changed')
        if len(chunk['rows'])!=len(expected):raise ValueError('Chunk size')
        for case,row in zip(expected,chunk['rows']):
            if row['seed']!=case['seed'] or case['seed'] in rows:raise ValueError('Duplicate or wrong seed')
            if row['side']!=case['side'] or row['load_regime']!=case['load_regime']:raise ValueError('Case mismatch')
            rows[case['seed']]=row
    if len(rows)!=len(plan_cases):raise RuntimeError(f'Only {len(rows)}/{len(plan_cases)} distinct cases ready')
    return summarize([rows[case['seed']] for case in plan_cases])

def finalize(out,stage):
    out=Path(out)
    if stage=='calibration':
        if (out/'calibration_manifest.json').exists():raise RuntimeError('Already sealed calibration')
        verify_checkpoint(out)
    elif stage=='validation':
        if (out/'seal_manifest.json').exists():raise RuntimeError('Validation already sealed')
        verify_calibration(out)
    else:
        if (out/'holdout.json').exists():raise RuntimeError('Holdout already exists')
        verify_seal(out)
    result=assemble(out,stage)
    if stage=='calibration':
        _write_csv(out/'calibration_pairs.csv',result['rows'])
        write(out/'calibration_summary.json',{k:v for k,v in result.items() if k!='rows'})
        write(out/'calibration_manifest.json',{'version':'V110','sha256':{name:sha(out/name) for name in CALIB}})
    elif stage=='validation':
        result['bootstrap']=bootstrap([r for r in result['rows'] if r['fault_count']>0],110020)
        write(out/'validation.json',result)
        write(out/'selection.json',select(result,read(out/'protocol.json')['gate']))
        write(out/'seal_manifest.json',{'version':'V110','sha256':{name:sha(out/name) for name in SEALED}})
        _write_csv(out/'validation_pairs.csv',result['rows'])
    else:
        result['bootstrap']=bootstrap([r for r in result['rows'] if r['fault_count']>0],110021)
        result['deployed_policy']=read(out/'selection.json')['selected_policy']
        result['note']='Independent holdout, policy sealed at validation; synthetic only.'
        write(out/'holdout.json',result)
        _write_csv(out/'holdout_pairs.csv',result['rows'])
    print('Finalized',stage,result['topologies'],flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--phase',choices=['all','freeze','calibration','validation','holdout','batch','finalize'],default='all')
    parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--stage',choices=['calibration','validation','holdout'])
    parser.add_argument('--start',type=int,default=0)
    parser.add_argument('--count',type=int,default=3)
    a=parser.parse_args()
    if a.phase=='batch':return batch(a.out,a.stage,a.start,a.count)
    if a.phase=='finalize':return finalize(a.out,a.stage)
    if a.phase in ('all','freeze'):freeze(a.out)
    if a.phase in ('all','calibration'):calibrate(a.out)
    if a.phase in ('all','validation'):validate(a.out)
    if a.phase in ('all','holdout'):holdout(a.out)
if __name__=='__main__':main()
