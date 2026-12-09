"""V108: independent counterfactual admissibility on completed observations.

All stress profiles are derived from past awake-source measurements.
The guard compares the same awake set and battery state against V69.
It is a model check, not proof of actual future network performance.
"""
from __future__ import annotations
from statistics import mean
from v69_data import energy_from_rates
from v77_service import stress_rates
from v101_capstone import path_safety
from v93_coverage import sensing_masks,predict_connected_coverage

def check_candidate(net,battery,baseline,candidate,awake,history,
                    min_mean_gain=.0003,max_stress_ratio=1.,horizons=(3,8,15)):
    scen=stress_rates(history,len(battery));masks,total=sensing_masks(net)
    ratios=[];fails=[]
    scenarios=[]
    # Stage 1: cheap energy filter for every stress profile.
    for label,rates in scen.items():
        active=[rate if i in awake else 0. for i,rate in enumerate(rates)]
        b=energy_from_rates(net,baseline,active)
        a=energy_from_rates(net,candidate,active)
        ratios.append(sum(a[1:])/max(1e-12,sum(b[1:])))
        scenarios.append((label,active,b,a))
    avg=mean(ratios) if ratios else float('inf')
    if avg>1-min_mean_gain:fails.append('no_mean_energy_gain')
    if max(ratios,default=float('inf'))>max_stress_ratio:fails.append('stress_energy_regret')
    # Only promising energy candidates reach expensive multi-horizon tests.
    if not fails:
        for label,active,b,a in scenarios:
            if not path_safety(net,battery,baseline,candidate,awake,active,.06):
                fails.append('path_feasibility:'+label);break
            for h in horizons:
                cb=predict_connected_coverage(net,masks,total,battery,baseline,active,h)
                ca=predict_connected_coverage(net,masks,total,battery,candidate,active,h)
                if ca+1e-9<cb:fails.append('connected_coverage:'+label)
                for i in range(1,len(battery)):
                    if battery[i]<=0:continue
                    ba=max(0.,battery[i]-h*b[i]);aa=max(0.,battery[i]-h*a[i])
                    if aa+1e-9<.985*ba:fails.append('relay_reserve:'+label)
                if fails:break
            if fails:break
    return not fails,{'mean_ratio':round(avg,8),'worst_ratio':round(max(ratios,default=float('inf')),8),
                      'failures':sorted(set(fails)),'stress_modes':len(ratios)}
