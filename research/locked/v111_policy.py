"""V111: connected-component sleep & battery-reserve exchange ACO.

Structural design note: V69 uses minimum-hop-cost routing, so demanding strictly
lower instantaneous total TX energy is mathematically incompatible with nontrivial
route rewires on this graph. A small *explicit* efficiency budget buys relay reserve
when useful. The untouched V69 target remains the validation arbiter.
"""
from __future__ import annotations
from dataclasses import dataclass
from statistics import mean
from v110_policy import AuditedJointACO,V110Config
from v68_core import edge_tx
from v69_data import observed_rates,energy_from_rates
from v77_service import stress_rates
from v73_faults import check_rooted_repair
from v93_coverage import sensing_masks,coverage_of,predict_connected_coverage
from v107_explorer import neighbors

@dataclass(frozen=True)
class V111Config(V110Config):
    max_route_total_cost_ratio:float=1.00085
    max_route_per_path_ratio:float=1.11
    min_relay_reserve_gain:float=.00025
    route_alternatives:int=60
    isolated_sleep_period:int=5
    isolated_max_per_round:int=1
    require_zero_sensing_coverage_loss:bool=False

class SafeSpareACO(AuditedJointACO):
    def __init__(self,seed,config=None,*risk):
        super().__init__(seed,config or V111Config(),*risk)
        self.v111_isolated_sleeps=0
        self.v111_reserve_accepted=0
        self.v111_reserve_checks=0
        self.v111_isolated_log=[]

    def guard_duty(self,net,battery,tree,history,proposed_awake,already_counted=False):
        awake,info=super().guard_duty(net,battery,tree,history,proposed_awake,already_counted)
        # Unreachable sources cannot deliver under any admissible parent tree.
        # Reserve activation decisions on a deterministic cadence, while still
        # counting their latent offers as missed traffic in the evaluator.
        if self._duty_round % self.config.isolated_sleep_period:
            return awake,{**info,'v111_isolated_sleep':0}
        alive={i for i in range(1,len(battery)) if battery[i]>1e-12}
        unreachable=alive-set(tree)
        options=list(sorted(unreachable&set(awake),key=lambda i:(observed_rates(history,len(battery))[i],i)))
        selected=[]
        if options:
            masks,denom=sensing_masks(net)
            base=coverage_of(masks,awake,denom)
            for i in options:
                if len(selected)>=self.config.isolated_max_per_round:break
                after=set(awake)-set(selected)-{i}
                if self.config.require_zero_sensing_coverage_loss and coverage_of(masks,after,denom)+1e-10<base:
                    continue
                selected.append(i)
        if selected:
            self.v111_isolated_sleeps+=len(selected)
            self.v111_isolated_log.append((self._duty_round,tuple(selected)))
            for i in selected:
                self.slept_counts[i]=self.slept_counts.get(i,0)+1
            awake=frozenset(set(awake)-set(selected))
        return awake,{**info,'v111_isolated_sleep':len(selected)}

    def choose_guarded(self,net,battery,history,baseline,model,calibration,round_idx,
                       observed_faults=frozenset(),service_history=()):
        tree,info,awake=super().choose_guarded(net,battery,history,baseline,model,calibration,round_idx,
                                             observed_faults,service_history)
        if info['accepted']:return tree,info,awake
        if round_idx-self.last_accept<self.config.route_cooldown:return tree,info,awake
        scenarios=stress_rates(history,len(battery));awake_set=set(awake)
        base_costs={k:energy_from_rates(net,baseline,[r if i in awake_set else 0. for i,r in enumerate(rates)])
                    for k,rates in scenarios.items()}
        rate=observed_rates(history,len(battery))
        masks,denom=sensing_masks(net)
        best=None
        for score,node,parent,candidate in neighbors(net,battery,baseline,self.pheromone,self.config.route_alternatives):
            self.v111_reserve_checks+=1
            if not check_rooted_repair(net,candidate,battery):continue
            old=baseline[node]
            if old==0 or battery[old]<=1e-12:continue
            # Protect a relay whose estimated battery draw is meaningfully reduced.
            ratios=[];benefits=[];ok=True
            for label,rates in scenarios.items():
                active=[r if i in awake_set else 0. for i,r in enumerate(rates)]
                bc=base_costs[label];ac=energy_from_rates(net,candidate,active)
                total=sum(bc[1:]);new_total=sum(ac[1:]);ratio=new_total/max(1e-12,total)
                if ratio>self.config.max_route_total_cost_ratio:
                    ok=False;break
                relief=max(0.,bc[old]-ac[old]);damage=sum(max(0.,ac[i]-bc[i])/max(.1,battery[i]) for i in range(1,len(battery)))
                benefit=relief/max(.1,battery[old])-damage*.45
                if benefit<self.config.min_relay_reserve_gain:
                    ok=False;break
                ratios.append(ratio);benefits.append(benefit)
            if not ok:continue
            # All presently reachable awake sources must retain packet feasibility.
            from v101_capstone import path_safety
            if not path_safety(net,battery,baseline,candidate,awake_set,rate,
                               self.config.max_route_per_path_ratio-1.):continue
            # Forecasted connected coverage may not regress across short horizons.
            if any(predict_connected_coverage(net,masks,denom,battery,candidate,rate,h)+1e-9<
                   predict_connected_coverage(net,masks,denom,battery,baseline,rate,h)-1e-9
                   for h in (3,8)):continue
            value=(mean(benefits)-4*(mean(ratios)-1),-score)
            if best is None or value>best[0]:best=(value,candidate,node,parent,mean(ratios),mean(benefits))
        if best is None:return baseline,{**info,'v111_reserve':'no_candidate'},awake
        _,candidate,node,parent,ratio,gain=best
        self.last_accept=round_idx
        for e in tuple(self.pheromone):self.pheromone[e]=max(.5,self.pheromone[e]*(1-self.config.pheromone_evaporation))
        e=(node,parent);self.pheromone[e]=min(3.,self.pheromone.get(e,1.)+self.config.pheromone_reward)
        self.v111_reserve_accepted+=1;self.v110_accepted+=1
        self.v101_accepted_routes+=1
        self.v101_accept_log.append({'round':round_idx,'node':node,'parent':parent,
              'origin':'v111_reserve_balancer','energy_ratio':round(ratio,7),'reserve_gain':round(gain,7)})
        self.v110_audits.append({'round':round_idx,'status':'v111_reserve_accepted','node':node,'parent':parent})
        return candidate,{**info,'accepted':True,'changed_nodes':1,'reason':'v111_relay_reserve_aco',
                          'v111_reserve_gain':round(gain,7),'v111_total_energy_ratio':round(ratio,7)},awake
