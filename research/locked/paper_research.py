"""Reproducible WSN paper-style study on Intel Lab aggregate directed PDR.

Only the positions and long-run directed PDR originated from real measurements.
All coverage, packet outcomes, energy, route choices, and uncertainties are modeled.
Stdlib-only; no tuning after holdout inspection. See PROTOCOL_LOCK.json.
"""
from __future__ import annotations
import argparse, csv, hashlib, html, json, math, platform, random, statistics, sys
from pathlib import Path
from collections import defaultdict
import intel_lab

ROOT=Path(__file__).resolve().parent
ARMS=('reactive_aco','reserve_joint_aco','efficiency_aco','dijkstra_all','greedy_dijkstra')
NAMES={**intel_lab.NAMES,'dijkstra_all':'Dijkstra All-On (non-ACO)',
       'greedy_dijkstra':'Greedy Coverage + Dijkstra (non-ACO)'}
METRICS=('connected_coverage','sensing_coverage','delivery_per_potential',
         'delivery_per_offered','energy_mj','energy_per_delivery_mj','active_sensors',
         'relay_awake','delivered_packets')


def load_protocol():
    p=ROOT/'PROTOCOL_LOCK.json'
    protocol=json.loads(p.read_text(encoding='utf8'))
    assert protocol['study_protocol']=='intel_lab_v1_frozen' and protocol['splits']['holdout']['start']==70000
    assert all(len({x['start']+i for i in range(x['count'])})==x['count'] for x in protocol['splits'].values())
    return protocol,hashlib.sha256(p.read_bytes()).hexdigest()


def baseline_sources(parents,ids,masks,greedy):
    reachable=set(parents).intersection(ids)
    if not greedy: return reachable
    target=intel_lab.union_covered(masks,reachable)
    if not target:return set()
    selected=set();covered=set()
    while len(covered)<.96*len(target):
        options=[(len(masks[n]-covered),-n,n) for n in reachable-selected]
        if not options:break
        gain,_,best=max(options)
        if gain<=0:break
        selected.add(best);covered.update(masks[best])
    return selected


def eval_baseline(seed,count,min_pdr,radius,rounds,greedy,coords,links):
    ids=tuple(range(1,count+1));loc={n:coords[n] for n in ids}
    incoming=intel_lab.build_reverse(links,ids,min_pdr)
    parent=intel_lab.route_tree(incoming,'reactive_aco',random.Random(0),{}, {},jitter=False)
    masks,total=intel_lab.grid_coverage(ids,loc,radius)
    sources=baseline_sources(parent,ids,masks,greedy)
    connected={n for n in sources if intel_lab.expectation_of_path(n,parent,links)}
    awake=intel_lab.relay_set(sources,parent)
    sensing=len(intel_lab.union_covered(masks,sources))/total
    coverage=len(intel_lab.union_covered(masks,connected))/total
    total_delivered=0;total_energy=0.
    for rd in range(rounds):
        energy=.018*len(sources)+.006*len(awake)
        for source in sorted(sources):
            for hop,(u,v,pdr) in enumerate(intel_lab.expectation_of_path(source,parent,links)):
                energy+=.11
                draw=random.Random((seed*1103515245+rd*12347+source*3911+u*131+v*983+hop*1009)&0xffffffff).random()
                if draw>pdr:break
                energy+=.045
                if v==0:total_delivered+=1
        total_energy+=energy
    return {
      'mean_sensing_coverage':round(sensing,5),'mean_connected_coverage':round(coverage,5),
      'delivered_packets':total_delivered,'potential_packets':count*rounds,
      'total_energy_mj_model':round(total_energy,5),
      'awake_nodes':len(awake),'sensing_nodes':len(sources),
      'mean_delivery_over_potential':round(total_delivered/(count*rounds),5),
    }


def canonical_row(split,scenario,count,seed,arm,s):
    offered=s['sensing_nodes']*scenario['rounds']
    energy=s['total_energy_mj_model']
    delivered=s['delivered_packets']
    return {'split':split,'scenario':scenario['id'],'motes':count,'seed':seed,
      'algorithm_key':arm,'algorithm':NAMES[arm],
      'connected_coverage':s['mean_connected_coverage'],
      'sensing_coverage':s['mean_sensing_coverage'],
      'delivery_per_potential':round(delivered/s['potential_packets'],8),
      'delivery_per_offered':round(delivered/offered,8) if offered else 0.,
      'energy_mj':energy,
      'energy_per_delivery_mj':round(energy/delivered,8) if delivered else 0.,
      'active_sensors':s['sensing_nodes'],'relay_awake':s['awake_nodes'],
      'delivered_packets':delivered,'offered_packets':offered,
      'potential_packets':s['potential_packets']}


def make_rows(protocol,mode='full'):
    coords=intel_lab.locations();links=intel_lab.parse_connectivity()
    assert len(coords)==54 and len(links)==2916
    outputs=[]
    for split,range_ in protocol['splits'].items():
        seeds=range(range_['start'],range_['start']+(range_['count'] if mode=='full' else min(2,range_['count'])))
        for sc in (protocol['scenarios'] if mode=='full' else protocol['scenarios'][:1]):
            for count in protocol['mote_counts']:
                for seed in seeds:
                    experiment=intel_lab.trial(seed,count,sc['min_pdr'],sc['radius_m'],sc['rounds'])
                    for arm in intel_lab.ALGORITHMS:
                        outputs.append(canonical_row(split,sc,count,seed,arm,experiment['algorithms'][arm]['summary']))
                    for greedy,arm in ((False,'dijkstra_all'),(True,'greedy_dijkstra')):
                        result=eval_baseline(seed,count,sc['min_pdr'],sc['radius_m'],sc['rounds'],greedy,coords,links)
                        outputs.append(canonical_row(split,sc,count,seed,arm,result))
            print(f'{split}: {sc["id"]} - {len(outputs)} rows total',flush=True)
    return outputs


def avg(rows,field):return statistics.mean(float(x[field]) for x in rows)


def bootstrap_paired(rows,compare,baseline,metric,n=2500):
    byseed=defaultdict(dict)
    for r in rows:
        if r['algorithm_key'] in (compare,baseline):byseed[int(r['seed'])][r['algorithm_key']]=float(r[metric])
    differences=[v[compare]-v[baseline] for k,v in sorted(byseed.items()) if len(v)==2]
    if not differences:return None
    rng=random.Random(20261118+len(differences)*71+len(metric)*13+len(compare))
    values=sorted(statistics.mean(rng.choices(differences,k=len(differences))) for _ in range(n))
    return {'mean_diff':round(statistics.mean(differences),7),
      'ci95':[round(values[int(.025*n)],7),round(values[min(n-1,int(.975*n))],7)],
      'unit':'paired Monte Carlo seed, same measured PDR matrix',
      'paired_seeds':len(differences)}


def report_analysis(rows,protocol):
    groups=defaultdict(list)
    for r in rows:groups[(r['split'],r['scenario'],r['motes'],r['algorithm_key'])].append(r)
    summaries=[]
    for (split,sc,ct,arm),subset in sorted(groups.items()):
        d={'split':split,'scenario':sc,'motes':ct,'algorithm_key':arm,'algorithm':NAMES[arm],
           'seed_count':len(subset)}
        d.update({m:round(avg(subset,m),7) for m in METRICS})
        summaries.append(d)
    comparisons=[]
    for sc in protocol['scenarios']:
        for ct in protocol['mote_counts']:
            sub=[r for r in rows if r['split']=='holdout' and r['scenario']==sc['id'] and r['motes']==ct]
            for arm in ARMS[1:]:
                for metric in ('connected_coverage','delivery_per_potential','energy_mj','energy_per_delivery_mj'):
                    b=bootstrap_paired(sub,arm,'reactive_aco',metric)
                    if b:comparisons.append({'scenario':sc['id'],'motes':ct,'algorithm_key':arm,
                                             'baseline':'reactive_aco','metric':metric,**b})
    return {'study_protocol':protocol['study_protocol'], 'tables':summaries,'comparisons':comparisons,
      'interpretation_notes':[
       'All rows share ONE measured topology and ONE aggregate PDR matrix; different seeds are synthetic Monte Carlo draws, NOT independent field deployments.',
       'Connected and sensing coverage are often equal by construction: all selected source sensors have a sink route; do not interpret equality as a separate empirical validation.',
       'Lower energy may result from suppressing sensor transmissions; report delivery per potential demand and per offered packet together.',
       'No radio packet logs, actual energy readings in mJ, sensing radii, initial battery budgets or longitudinal PDR are present.',
       'Baselines are independently implemented but use the same radii, PDR thresholds, packet draw function and mJ assumptions.',
       'No claimed network-lifetime improvement: not directly measured or simulated with calibrated per-node battery depletion.'
      ]}


def svg_lines(rows,protocol,field,ct=48,scenario='base',split='holdout'):
    data=[r for r in rows if r['motes']==ct and r['scenario']==scenario and r['split']==split and r['algorithm_key'] in intel_lab.ALGORITHMS]
    seeds=sorted(set(r['seed'] for r in data)); values=[float(r[field]) for r in data]
    W,H=1100,430;left,right,top,bottom=92,35,65,72
    if not values:return '<svg xmlns="http://www.w3.org/2000/svg"/>'
    lo=min(values);hi=max(values)
    if lo==hi:lo-=.05;hi+=.05
    pad=(hi-lo)*.08;lo-=pad;hi+=pad
    def X(seed):return left+(seed-min(seeds))/max(1,max(seeds)-min(seeds))*(W-left-right)
    def Y(v):return H-bottom-(v-lo)/(hi-lo)*(H-top-bottom)
    title={'connected_coverage':'Connected coverage (modeled)','sensing_coverage':'Sensing coverage (modeled)',
           'energy_mj':'Total energy, modeled mJ','delivery_per_potential':'Delivered / potential demand'}[field]
    cols={'reactive_aco':'#2563eb','reserve_joint_aco':'#0f766e','efficiency_aco':'#c2410c'}
    s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
       f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
       f'<text x="{W/2}" y="28" text-anchor="middle" font-size="20" font-weight="700" fill="#0f172a">{html.escape(title)} | Intel Lab | {ct} motes | {split}</text>',
       f'<text x="{W/2}" y="49" text-anchor="middle" font-size="12" fill="#475569">All seeds share the same measured PDR matrix; Monte Carlo results, not measured outcomes</text>']
    for i in range(6):
        y=top+i*(H-top-bottom)/5;v=hi-i*(hi-lo)/5
        s.append(f'<line x1="{left}" x2="{W-right}" y1="{y:.2f}" y2="{y:.2f}" stroke="#e2e8f0"/>')
        s.append(f'<text x="{left-7}" y="{y+4:.2f}" font-size="12" text-anchor="end" fill="#475569">{v:.3f}</text>')
    for j in range(0,len(seeds),max(1,len(seeds)//8)):
        seed=seeds[j];s.append(f'<text x="{X(seed):.1f}" y="{H-bottom+24}" font-size="11" text-anchor="middle" fill="#475569">{seed}</text>')
    for z,arm in enumerate(intel_lab.ALGORITHMS):
        rr=sorted([r for r in data if r['algorithm_key']==arm],key=lambda a:a['seed'])
        points=' '.join(f'{X(r["seed"]):.2f},{Y(float(r[field])):.2f}' for r in rr)
        s.append(f'<polyline fill="none" stroke="{cols[arm]}" stroke-width="2.5" points="{points}"/>')
        for r in rr:
            s.append(f'<circle cx="{X(r["seed"]):.2f}" cy="{Y(float(r[field])):.2f}" r="2.3" fill="{cols[arm]}"/>')
        xx=left+z*306;s.append(f'<line x1="{xx}" x2="{xx+23}" y1="{H-20}" y2="{H-20}" stroke="{cols[arm]}" stroke-width="3"/>')
        s.append(f'<text x="{xx+28}" y="{H-16}" font-size="13" fill="#334155">{html.escape(NAMES[arm])}</text>')
    s.append('</svg>');return '\n'.join(s)


def html_report(analysis,protocol):
    tables=[x for x in analysis['tables'] if x['split']=='holdout' and x['scenario']=='base']
    table=''.join('<tr>'+''.join(f'<td>{html.escape(str(v))}</td>' for v in [x['motes'],x['algorithm'],
            f"{x['connected_coverage']*100:.2f}%", f"{x['delivery_per_potential']*100:.2f}%",f"{x['energy_mj']:.2f}",f"{x['energy_per_delivery_mj']:.3f}"])+'</tr>' for x in tables)
    return f'''<!doctype html><html lang="vi"><head><meta charset="utf-8"/><title>ACO WSN | Báo cáo thực nghiệm Intel Lab</title>
<style>body{{font-family:Arial,sans-serif;max-width:1200px;margin:auto;padding:32px;color:#10202d;background:#f7fafc}}.panel{{background:white;border:1px solid #e2e8f0;border-radius:14px;padding:22px;margin:20px 0}}h1{{color:#123355}}table{{border-collapse:collapse;width:100%}}td,th{{padding:12px 8px;border-bottom:1px solid #ddd;text-align:left}}th{{background:#eef5fb}}object{{width:100%}}.warn{{border-left:5px solid #db9227;padding:12px;background:#fff8e8}}</style></head><body>
<h1>Thực nghiệm ACO–WSN trên dữ liệu liên kết Intel Berkeley Lab</h1><p><strong>Bản ghi kết quả mô phỏng, không phải đo lường năng lượng hay tỷ lệ phủ thực tế.</strong></p>
<div class="panel"><h2>Thiết kế và truy xuất nguồn</h2><p>Bố trí gốc: 54 mote (Intel Lab, 2004). Mạng thí nghiệm: 48 và 54 mote; ba chế độ: bình thường, PDR nghiêm ngặt hơn, bán kính cảm nhận thấp hơn.</p><p>Seed calibration: {protocol['splits']['calibration']['count']}; validation: {protocol['splits']['validation']['count']}; holdout: {protocol['splits']['holdout']['count']} (không trùng nhau). Tổng số lượt mô phỏng độc lập theo cấu hình: {sum(x['count'] for x in protocol['splits'].values())*len(protocol['scenarios'])*len(protocol['mote_counts'])}.</p><p>Mỗi lượt chạy dùng 24 vòng. Trình bày các giá trị của hai quy mô cho chế độ cơ sở ở HOLDOUT.</p></div>
<div class="panel"><h2>Kết quả holdout chế độ cơ sở</h2><table><thead><tr><th>Mote</th><th>Thuật toán</th><th>Connected coverage (mô hình)</th><th>Gói nhận / nhu cầu</th><th>Tổng năng lượng (mJ mô hình)</th><th>mJ / gói nhận</th></tr></thead><tbody>{table}</tbody></table></div>
<div class="panel"><h2>Biểu đồ coverage theo seed</h2><object data="FIGURES/connected_coverage_48_holdout.svg" type="image/svg+xml"></object></div>
<div class="panel"><h2>Biểu đồ năng lượng theo seed</h2><object data="FIGURES/energy_mj_48_holdout.svg" type="image/svg+xml"></object></div>
<div class="panel"><h2>Biểu đồ gói nhận theo seed</h2><object data="FIGURES/delivery_per_potential_48_holdout.svg" type="image/svg+xml"></object></div>
<div class="panel warn"><b>Giới hạn:</b> số seed là lặp lại Monte Carlo trên MỘT bộ PDR đo thực duy nhất; không tương đương 48 mạng ngoài hiện trường. Năng lượng chỉ dựa vào hệ số TX/RX và duty mô hình; chưa có phép đo tuổi thọ pin thật. Độ phủ là hình học đĩa với bán kính giả định, không có đo thực môi trường.</div>
<div class="panel"><h2>Tài liệu & tái lập</h2><p>Xem <code>PROTOCOL_LOCK.json</code>, <code>RAW_RESULTS.csv</code>, <code>SUMMARY.json</code>, <code>README_NCKH.md</code>. Bấm <code>CHAY_LAI_TOAN_BO_NCKH.bat</code> để tái tạo kết quả bằng Python 3.11–3.13.</p><p>Nguồn Intel Lab: <a href="https://db.lcs.mit.edu/labdata/labdata.html">Trang dữ liệu gốc</a>.</p></div></body></html>'''


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=('full','smoke'),default='full')
    parser.add_argument('--out',default=None)
    args=parser.parse_args()
    protocol,locked_hash=load_protocol()
    status=intel_lab.read_status()
    if not status['connectivity_ready']:raise RuntimeError('Intel Lab data unavailable or incomplete')
    if not status['connectivity_mode'].startswith('bundled_'):
        raise RuntimeError('Source PDR has been replaced; frozen research protocol requires bundled fingerprint for reproducibility')
    out=Path(args.out).resolve() if args.out else ROOT/'NCKH_REPORT'
    out.mkdir(parents=True,exist_ok=True);(out/'FIGURES').mkdir(exist_ok=True)
    rows=make_rows(protocol,args.mode)
    columns=list(rows[0]);f=out/'RAW_RESULTS.csv'
    with f.open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.DictWriter(h,fieldnames=columns);w.writeheader();w.writerows(rows)
    a=report_analysis(rows,protocol)
    a['run_mode']=args.mode
    a['source_pdr_sha256']=status['connectivity_sha256'];a['protocol_sha256']=locked_hash
    a['script_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    a['python_version']=platform.python_version()
    a['run_rows']=len(rows);a['actual_trial_count']=len(rows)//len(ARMS)
    (out/'SUMMARY.json').write_text(json.dumps(a,ensure_ascii=False,indent=2),encoding='utf8')
    for metric in ('connected_coverage','sensing_coverage','energy_mj','delivery_per_potential'):
        (out/'FIGURES'/f'{metric}_48_holdout.svg').write_text(svg_lines(rows,protocol,metric),encoding='utf8')
    (out/'INDEX.html').write_text(html_report(a,protocol),encoding='utf8')
    sha={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file() and p.name!='MANIFEST.json'}
    (out/'MANIFEST.json').write_text(json.dumps({'checksums_sha256':sha,'protocol_sha256':locked_hash,
        'source_pdr_sha256':status['connectivity_sha256'],'mode':args.mode},indent=2),encoding='utf8')
    print(f'DONE {args.mode}: {len(rows)//len(ARMS)} trials, {len(rows)} algorithm rows, {out}')

if __name__=='__main__':main()
