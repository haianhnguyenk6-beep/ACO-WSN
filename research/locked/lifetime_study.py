"""Counterfactual per-mote battery depletion study on measured Intel Lab PDR.

NO actual battery capacity, current draw, sensor lifetime, or field energy are measured.
Uses the frozen PDR file and documented first-order *scenario* energy constants.
Seeds, assumptions and splits are locked in LIFETIME_PROTOCOL_LOCK.json.
Python standard library only.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,random,statistics
from collections import defaultdict
from pathlib import Path
import intel_lab
import paper_research
ROOT=Path(__file__).resolve().parent
PROTOCOL=ROOT/'LIFETIME_PROTOCOL_LOCK.json'
ARMS=paper_research.ARMS


def protocol():
    d=json.loads(PROTOCOL.read_text(encoding='utf-8'))
    assert d['kind']=='exploratory_counterfactual_lifetime_v1'
    splits=[set(range(x['start'],x['start']+x['count'])) for x in d['seed_splits'].values()]
    assert not splits[0].intersection(splits[1]),'Overlapping seeds'
    return d


def link_scenario(links,seed,scenario):
    if scenario=='original_pdr':return links
    if scenario!='link_degradation':raise ValueError('Unknown scenario')
    # Common per-edge perturbations across all algorithms for matched comparisons.
    rng=random.Random(seed*1009+8804)
    return {(a,b):p*(0.5 if rng.random()<0.2 else 1.) for (a,b),p in sorted(links.items())}


def battery_budgets(ids,seed,capacity,scenario):
    if scenario=='uniform_battery':return {i:capacity for i in ids}
    if scenario!='heterogeneous_battery':raise ValueError('Unknown battery case')
    rng=random.Random(seed*1213+107)
    return {i:capacity*rng.uniform(0.7,1.3) for i in ids}


def choose_arm(ids,coords,links,mode,seed,round_i,pr,available,masks):
    active_ids=tuple(i for i in ids if i in available)
    if not active_ids:return {},set(),set()
    reverse=intel_lab.build_reverse(links,active_ids,pr['min_pdr'])
    if mode in intel_lab.ALGORITHMS:
        # Re-run ACO when reconvergence is requested, not always static routes.
        parent,_=intel_lab.optimize_routing(links,active_ids,pr['min_pdr'],mode,seed+round_i*101,{})
    else:
        parent=intel_lab.route_tree(reverse,'reactive_aco',random.Random(0),{}, {},jitter=False)
    if mode in intel_lab.ALGORITHMS:
        goal={'reactive_aco':1.,'reserve_joint_aco':.96,'efficiency_aco':.87}[mode]
        sources=(set(parent) if mode=='reactive_aco' else
                intel_lab.choose_sources(mode,active_ids,parent,masks,{},seed+round_i*31,goal))
    else:
        sources=paper_research.baseline_sources(parent,set(active_ids),masks,mode=='greedy_dijkstra')
    sources={n for n in sources if intel_lab.expectation_of_path(n,parent,links)}
    awake=intel_lab.relay_set(sources,parent)
    return parent,sources,awake


def live_path(node,parent,links,available):
    """End-of-round connectivity; sink has no battery budget."""
    path=intel_lab.expectation_of_path(node,parent,links)
    return node in available and bool(path) and all(u in available and (v==0 or v in available) for u,v,_ in path)

def simulate(seed,count,mode,link_mode,battery_mode,capacity,pr,coords,links):
    ids=tuple(range(1,count+1));area={i:coords[i] for i in ids}
    masks,total=intel_lab.grid_coverage(ids,area,pr['radius_m'])
    battery=battery_budgets(ids,seed,capacity,battery_mode)
    original=dict(battery); available=set(ids);fnd=None;hnd=None
    link=link_scenario(links,seed,link_mode)
    parent={};sources=set();awake=set()
    coverage_series=[];delivery_series=[];energy_series=[];alive_series=[]
    rd_first_joint_failure=None;bad_streak=0;cumul_delivered=0.;replans=0
    for rd in range(1,pr['max_rounds']+1):
        if (rd-1)%pr['reopt_every_rounds']==0:
            parent,sources,awake=choose_arm(ids,area,link,mode,seed,rd-1,pr,available,masks)
            replans+=1
        # Sensors and relays consume energy individually; no sink energy budget.
        for node in sorted(sources):
            if node in available:
                battery[node]=max(0.,battery[node]-min(battery[node],pr['sense_mj']))
        for node in sorted(awake):
            if node in available:
                battery[node]=max(0.,battery[node]-min(battery[node],pr['awake_mj']))
        # Packet route requires fully alive nodes at the start of its attempt.
        offered=sorted(n for n in sources if battery.get(n,0)>1e-10)
        delivered=0
        for n in offered:
            path=intel_lab.expectation_of_path(n,parent,link)
            if not path:continue
            for hop,(src,dst,pdr) in enumerate(path):
                if battery.get(src,0)+1e-12<pr['tx_mj']:break
                if dst!=0 and battery.get(dst,0)+1e-12<pr['rx_mj']:break
                battery[src]-=pr['tx_mj']
                # Same per-edge/per-round draw across arms; changing routes changes observed draws.
                draw=random.Random((seed*1103515245+(rd-1)*12347+n*3911+src*131+dst*983+hop*1009)&0xffffffff).random()
                if draw>pdr:break
                if dst!=0:battery[dst]-=pr['rx_mj']
                if dst==0:delivered+=1
        dead={i for i in available if battery[i]<=1e-10}
        if dead:
            available-=dead
            if fnd is None:fnd=rd
        if hnd is None and len(available)<=count//2:hnd=rd
        live_sources={n for n in sources if live_path(n,parent,link,available)}
        sensed=len(intel_lab.union_covered(masks,live_sources))/total
        delivered_ratio=delivered/count
        consumed=sum(original.values())-sum(battery.values())
        energy_series.append(consumed);coverage_series.append(sensed);delivery_series.append(delivered_ratio)
        alive_series.append(len(available));cumul_delivered+=delivered
        bad=(sensed<pr['joint_coverage_threshold'] or delivered_ratio<pr['joint_delivery_threshold'])
        bad_streak=bad_streak+1 if bad else 0
        if bad_streak>=pr['consecutive_failure_rounds'] and rd_first_joint_failure is None:
            rd_first_joint_failure=rd-pr['consecutive_failure_rounds']+1
        if not available:
            # Full exhaustion early; rest of the horizon has zero service and no additional energy.
            coverage_series.extend([0.]*(pr['max_rounds']-rd));delivery_series.extend([0.]*(pr['max_rounds']-rd))
            energy_series.extend([consumed]*(pr['max_rounds']-rd));alive_series.extend([0]*(pr['max_rounds']-rd))
            if rd_first_joint_failure is None:rd_first_joint_failure=rd+1
            break
    total_energy=energy_series[-1];rmax=pr['max_rounds'];r= lambda x:round(x,6)
    joint_rounds=sum(c>=pr['joint_coverage_threshold'] and d>=pr['joint_delivery_threshold'] for c,d in zip(coverage_series,delivery_series))
    return {'first_node_dead_round':fnd if fnd is not None else rmax+1,
            'fnd_censored':int(fnd is None),
            'half_nodes_dead_round':hnd if hnd is not None else rmax+1,
            'hnd_censored':int(hnd is None),
            'joint_service_end_round':rd_first_joint_failure if rd_first_joint_failure is not None else rmax+1,
            'joint_censored':int(rd_first_joint_failure is None),
            'joint_service_rounds':joint_rounds,
            'average_connected_coverage':r(statistics.mean(coverage_series)),
            'average_delivery_per_potential':r(statistics.mean(delivery_series)),
            'delivered_packets':int(cumul_delivered),
            'total_sensor_energy_mj_model':r(total_energy),
            'energy_per_delivered_mj_model':r(total_energy/cumul_delivered) if cumul_delivered else None,
            'alive_end':alive_series[-1],'route_recomputations':replans,
            'battery_total_initial_mj':r(sum(original.values()))}


def rows_for(pr,mode):
    coords=intel_lab.locations();links=intel_lab.parse_connectivity()
    result=[]
    for split,ss in pr['seed_splits'].items():
        seeds=range(ss['start'],ss['start']+(ss['count'] if mode=='full' else min(1,ss['count'])))
        for count in pr['mote_counts']:
            for exp in pr['experiments']:
                for cap in pr['battery_capacity_mj_per_node']:
                    for seed in seeds:
                        for alg in ARMS:
                            r=simulate(seed,count,alg,exp['link_mode'],exp['battery_mode'],cap,pr,coords,links)
                            result.append(dict(split=split,seed=seed,motes=count,scenario=exp['id'],
                                     link_mode=exp['link_mode'],battery_mode=exp['battery_mode'],
                                     battery_capacity_mj=cap,algorithm_key=alg,algorithm=paper_research.NAMES[alg],**r))
                print(f'{split} | {count} motes | {exp["id"]}: {len(result)} result rows',flush=True)
    return result


def summarize(rows):
    groups=defaultdict(list)
    for r in rows:groups[(r['split'],r['motes'],r['scenario'],r['battery_capacity_mj'],r['algorithm_key'])].append(r)
    out=[]
    for k,entries in sorted(groups.items()):
        d=dict(zip(('split','motes','scenario','battery_capacity_mj','algorithm_key'),k))
        d['algorithm']=paper_research.NAMES[k[-1]];d['n_seeds']=len(entries)
        for f in ('first_node_dead_round','half_nodes_dead_round','joint_service_end_round','joint_service_rounds',
                  'average_connected_coverage','average_delivery_per_potential','delivered_packets','total_sensor_energy_mj_model','alive_end'):
            d[f+'_mean']=round(statistics.mean(float(v[f]) for v in entries),5)
        for flag in ('fnd_censored','hnd_censored','joint_censored'):
            d[flag+'_count']=sum(v[flag] for v in entries)
        out.append(d)
    return out


def paired_ci(rows,metric,mode='holdout',n=1500):
    by=defaultdict(dict)
    for r in rows:
        if r['split']==mode:by[(r['motes'],r['scenario'],r['battery_capacity_mj'],r['seed'])][r['algorithm_key']]=r[metric]
    combos=defaultdict(list)
    for (count,sc,cap,seed),group in by.items():
        if 'reactive_aco' not in group:continue
        for arm in ARMS[1:]:
            if arm in group:
                combos[(count,sc,cap,arm)].append(group[arm]-group['reactive_aco'])
    results=[]
    for (count,sc,cap,arm),deltas in sorted(combos.items()):
        rng=random.Random(200906+count*37+int(cap*10)+len(sc)*19+len(arm))
        means=sorted(statistics.mean(rng.choices(deltas,k=len(deltas))) for i in range(n))
        results.append({'motes':count,'scenario':sc,'battery_capacity_mj':cap,'algorithm_key':arm,
                        'vs':'reactive_aco','metric':metric,'n_paired_seeds':len(deltas),
                        'mean_difference':round(statistics.mean(deltas),5),
                        'ci95_low':round(means[int(.025*n)],5),'ci95_high':round(means[min(n-1,int(.975*n))],5),
                        'warning':'Monte Carlo seed resampling, not between-field-site uncertainty'})
    return results


def line_chart(rows,filename,metric,sc='nominal',count=48,cap=6.,split='holdout'):
    selected=[r for r in rows if r['split']==split and r['motes']==count and r['scenario']==sc and r['battery_capacity_mj']==cap]
    if not selected:return
    seeds=sorted({r['seed'] for r in selected}); vals=[float(r[metric]) for r in selected];lo=min(vals);hi=max(vals)
    if hi==lo:hi+=1;lo-=1
    margin=(hi-lo)*.11;lo-=margin;hi+=margin
    w,h=1100,460;L,R,T,B=85,40,82,66
    X=lambda v:L+(v-min(seeds))/max(1,max(seeds)-min(seeds))*(w-L-R)
    Y=lambda v:h-B-(v-lo)/(hi-lo)*(h-B-T)
    colors={'reactive_aco':'#1555a0','reserve_joint_aco':'#008d78','efficiency_aco':'#d97706','dijkstra_all':'#8b5cf6','greedy_dijkstra':'#b91c1c'}
    from xml.sax.saxutils import escape
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><rect width="{w}" height="{h}" fill="white"/>',
      f'<text x="{w/2}" y="30" text-anchor="middle" font-size="20" fill="#132c49" font-weight="bold">{escape(metric.replace("_"," ").title())} — {count} motes, {cap} mJ/node</text>',
      '<text x="550" y="52" text-anchor="middle" font-size="13" fill="#555">Counterfactual sensor-battery simulation — not measured lifetime</text>']
    for i in range(5):
        v=lo+(hi-lo)*i/4;y=Y(v);parts+=[f'<line x1="{L}" y1="{y:.1f}" x2="{w-R}" y2="{y:.1f}" stroke="#e5e7eb"/>',
        f'<text x="{L-12}" y="{y+5:.1f}" text-anchor="end" font-size="12" fill="#374151">{v:.1f}</text>']
    for idx,arm in enumerate(ARMS):
        seq=sorted((r for r in selected if r['algorithm_key']==arm),key=lambda r:r['seed'])
        dots=' '.join(f'{X(x["seed"]):.1f},{Y(float(x[metric])):.1f}' for x in seq)
        parts.append(f'<polyline points="{dots}" fill="none" stroke="{colors[arm]}" stroke-width="2.6"/>')
        for r in seq:parts.append(f'<circle cx="{X(r["seed"]):.1f}" cy="{Y(float(r[metric])):.1f}" r="3.2" fill="{colors[arm]}"/>')
        col=idx%3;row=idx//3;x=L+col*315;y=h-40+row*20
        parts.append(f'<line x1="{x}" x2="{x+25}" y1="{y}" y2="{y}" stroke="{colors[arm]}" stroke-width="4"/>')
        parts.append(f'<text x="{x+31}" y="{y+4}" font-size="12" fill="#22344c">{escape(paper_research.NAMES[arm].replace(" (non-ACO)",""))}</text>')
    parts.append('</svg>');Path(filename).write_text('\n'.join(parts),encoding='utf8')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode',choices=('smoke','full'),default='full');parser.add_argument('--out',default='LIFETIME_REPORT')
    a=parser.parse_args(argv);pr=protocol()
    status=intel_lab.read_status()
    if not status['connectivity_ready'] or status.get('connectivity_mode')!='bundled_quantized_measured_pdr':
        raise RuntimeError('Frozen Intel Lab PDR artifact unavailable or modified')
    out=ROOT/a.out;out.mkdir(parents=True,exist_ok=True);(out/'FIGURES').mkdir(exist_ok=True)
    raw=rows_for(pr,a.mode)
    with (out/'LIFETIME_RAW.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=list(raw[0]));writer.writeheader();writer.writerows(raw)
    summary=summarize(raw)
    with (out/'LIFETIME_SUMMARY.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
    comparisons={key:paired_ci(raw,key,n=1500 if a.mode=='full' else 200) for key in ('joint_service_rounds','delivered_packets','total_sensor_energy_mj_model')}
    (out/'PAIRED_CI.json').write_text(json.dumps(comparisons,indent=2,ensure_ascii=False),encoding='utf-8')
    (out/'PROVENANCE.json').write_text(json.dumps({'protocol_sha256':hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
        'pdr_sha256':status.get('connectivity_sha256'),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'measurement_class':'measured location and averaged PDR; all lifetime, coverage and energy outcomes are simulated',
        'run_mode':a.mode,'rows':len(raw)},indent=2),encoding='utf-8')
    if a.mode=='full':
        for m in ('joint_service_rounds','delivered_packets','total_sensor_energy_mj_model'):
            line_chart(raw,out/'FIGURES'/f'{m}_48_nominal.svg',m)
    print(f'COMPLETED {len(raw)} algorithm rows, {len(raw)//len(ARMS)} matched trials -> {out}',flush=True)
    return raw,summary

if __name__=='__main__':main()
