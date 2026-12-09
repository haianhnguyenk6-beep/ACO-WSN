"""Integrate externally recorded per-node V / current traces; never fabricates samples.

Input CSV headers: time_s,node_id,voltage_v,current_ma,state
Each sample describes the following interval (zero-order hold). Missing intervals,
oscilloscope resolution and sensor sleep current must be addressed by experimenter.
Output values are measured TRACE energies only, not battery-capacity estimates.
"""
from __future__ import annotations
import argparse,csv,json,math
from collections import defaultdict
from pathlib import Path
STATES={'tx','rx','idle','sense','sleep','other'}
COLUMNS=('time_s','node_id','voltage_v','current_ma','state')

def integrate(path,max_interval_s=1.0):
    rows=defaultdict(list)
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if not set(COLUMNS).issubset(reader.fieldnames or []):raise ValueError('Missing required CSV headers: '+','.join(COLUMNS))
        for ix,r in enumerate(reader,2):
            try:
                t=float(r['time_s']);v=float(r['voltage_v']);i=float(r['current_ma']);node=int(r['node_id']);state=r['state'].strip().lower()
            except (TypeError,ValueError) as e:raise ValueError(f'Invalid value at line {ix}') from e
            if not all(math.isfinite(x) for x in (t,v,i)) or t<0 or v<0 or i<0 or node<0 or state not in STATES:
                raise ValueError(f'Out-of-range observation at line {ix}')
            rows[node].append((t,v,i,state))
    if not rows:raise ValueError('No measurements provided')
    by_node={};dur=defaultdict(float);energy=defaultdict(float);gaps=[]
    for node,measurements in sorted(rows.items()):
        if len(measurements)<2:raise ValueError(f'Node {node} has fewer than two observations')
        stats=defaultdict(lambda:[0.,0.])
        for a,b in zip(measurements,measurements[1:]):
            dt=b[0]-a[0]
            if dt<=0:raise ValueError(f'Timestamps for node {node} must strictly increase')
            if dt>max_interval_s:
                gaps.append({'node_id':node,'start_s':a[0],'gap_s':dt})
                continue # never interpolate a long missing interval as measured activity
            dt_energy=a[1]*a[2]*dt # mV? V * mA = mW; mW*seconds = mJ
            stats[a[3]][0]+=dt;stats[a[3]][1]+=dt_energy
            dur[a[3]]+=dt;energy[a[3]]+=dt_energy
        by_node[str(node)]={k:{'sampled_duration_s':round(v[0],7),'integrated_energy_mj':round(v[1],7)} for k,v in stats.items()}
    return {'classification':'INTEGRATED EXTERNAL PHYSICAL MEASUREMENTS; do not infer battery lifetime without capacity/voltage curve',
            'source_file':str(Path(path).name),'aggregation':'piecewise constant samples; intervals above max_interval_s excluded',
            'max_valid_interval_s':max_interval_s,'nodes':len(rows),'rows':sum(len(x) for x in rows.values()),
            'discarded_long_gap_count':len(gaps),'discarded_gaps':gaps,
            'per_node':by_node,
            'by_state':{k:{'sampled_duration_s':round(dur[k],7),'integrated_energy_mj':round(energy[k],7)} for k in sorted(dur)},
            'total_measured_energy_mj':round(sum(energy.values()),7)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trace',required=True,help='Real measured CSV, not a fabricated fixture')
    p.add_argument('--output',default='MEASURED_POWER_SUMMARY.json')
    p.add_argument('--max-gap-seconds',type=float,default=1.0)
    a=p.parse_args()
    if not 0<a.max_gap_seconds<=3600:raise ValueError('max-gap-seconds must be 0..3600')
    report=integrate(a.trace,a.max_gap_seconds)
    Path(a.output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('Measured trace integrated:',report['rows'],'rows,',report['nodes'],'nodes,',report['total_measured_energy_mj'],'mJ')
    print('Excluded gaps:',report['discarded_long_gap_count'])

if __name__=='__main__':main()
